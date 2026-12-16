"""Build data/real_ci_failures.json from the public LogChunks data set.

LogChunks (Brandt, Panichella, Beller, 2020; CC-BY-4.0; doi:10.5281/zenodo.3632351):
797 real Travis CI build failures from 80 open-source GitHub repositories, each with the
manually labelled part of the log that explains why the build failed.

This script downloads the Hugging Face mirror, cleans each failure chunk, and marks
whether a failure REPEATS an earlier failure of the same repository (same error
signature). That label is the ground truth for scripts/learning_curve.py.

Usage:  python scripts/build_real_dataset.py      (the JSON is already in the repo)
"""
from __future__ import annotations

import io
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
from pathlib import Path

URL = ("https://huggingface.co/datasets/test-authoring/logchunks-build-failure-reason-span/"
       "resolve/main/logchunks/raw/LogChunks.zip")
OUT = Path(__file__).resolve().parent.parent / "data" / "real_ci_failures.json"
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]|\[[0-9;]*m")
REPEAT_THRESHOLD = 0.5   # Jaccard similarity of error signatures


def clean(chunk: str, limit: int = 1500) -> str:
    text = ANSI.sub("", chunk).replace("\r", "")
    lines = [l.rstrip() for l in text.splitlines() if l.strip()]
    text = "\n".join(lines)
    return text if len(text) <= limit else text[:limit] + "\n[...truncated]"


def signature(chunk: str) -> set[str]:
    """Words of the error with numbers, hex ids and paths removed."""
    t = ANSI.sub("", chunk).lower()
    t = re.sub(r"0x[0-9a-f]+|\d+", "#", t)
    t = re.sub(r"(/[\w.\-#]+)+", "/path", t)
    return set(re.findall(r"[a-z_][a-z_]{2,}", t))


def jaccard(a: set, b: set) -> float:
    return len(a & b) / max(1, len(a | b))


def main() -> None:
    print("Downloading LogChunks (24 MB)...")
    data = urllib.request.urlopen(URL, timeout=120).read()
    zf = zipfile.ZipFile(io.BytesIO(data))
    by_repo: dict[str, list[dict]] = defaultdict(list)
    for name in zf.namelist():
        if not (name.startswith("LogChunks/build-failure-reason/") and name.endswith(".xml")):
            continue
        language = name.split("/")[2]
        repo = Path(name).stem.replace("@", "/")
        root = ET.parse(io.BytesIO(zf.read(name))).getroot()
        for ex in root.findall("Example"):
            log = ex.findtext("Log") or ""
            m = re.search(r"(\d+)\.log", log)
            if not m:
                continue
            chunk = ex.findtext("Chunk") or ""
            by_repo[repo].append({
                "build_id": int(m.group(1)),
                "repo": repo,
                "language": language,
                "keywords": [k.strip() for k in (ex.findtext("Keywords") or "").split(",")
                             if k.strip()],
                "category": ex.findtext("Category"),
                "failure_log": clean(chunk),
                "_sig": signature(chunk),
            })
    failures = []
    for repo, items in by_repo.items():
        items.sort(key=lambda r: r["build_id"])          # Travis build ids grow over time
        for i, item in enumerate(items):
            best, best_id = 0.0, None
            for prev in items[:i]:
                s = jaccard(item["_sig"], prev["_sig"])
                if s > best:
                    best, best_id = s, prev["build_id"]
            item["order_in_repo"] = i + 1
            item["repeat_of_earlier"] = best >= REPEAT_THRESHOLD
            item["most_similar_earlier_build"] = best_id if best >= REPEAT_THRESHOLD else None
            item["similarity"] = round(best, 3)
            failures.append(item)
    for item in failures:
        del item["_sig"]
    failures.sort(key=lambda r: (r["repo"], r["build_id"]))
    repeats = sum(f["repeat_of_earlier"] for f in failures)
    out = {
        "source": "LogChunks: A Data Set for Build Log Analysis (Brandt, Panichella, Beller, "
                  "2020), https://doi.org/10.5281/zenodo.3632351, CC-BY-4.0. Mirror: "
                  "huggingface.co/datasets/test-authoring/logchunks-build-failure-reason-span",
        "method": f"repeat_of_earlier = error-signature Jaccard >= {REPEAT_THRESHOLD} with an "
                  "earlier failure of the same repository (numbers, ids and paths removed)",
        "summary": {"failures": len(failures), "repositories": len(by_repo),
                    "repeats": repeats, "repeat_share": round(repeats / len(failures), 3)},
        "failures": failures,
    }
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {OUT}: {len(failures)} failures, {len(by_repo)} repos, "
          f"{repeats} repeats ({repeats / len(failures):.0%}).")


if __name__ == "__main__":
    main()
