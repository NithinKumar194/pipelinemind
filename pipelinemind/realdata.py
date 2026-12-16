"""Real CI failures from the public LogChunks data set (see data/REAL_DATA.md)."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from .agent import PipelineEvent

REAL_FILE = Path(__file__).resolve().parent.parent / "data" / "real_ci_failures.json"
REAL_BANK_ID = "pipelinemind-realci"
_DATE = re.compile(r"\b(20[01]\d|202\d)-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])\b")


@lru_cache(maxsize=1)
def load_real(path: str | None = None) -> dict:
    return json.loads(Path(path or REAL_FILE).read_text(encoding="utf-8"))


def failures_for(repo: str) -> list[dict]:
    """One repository's failures in time order (Travis build ids increase over time)."""
    return sorted((f for f in load_real()["failures"] if f["repo"] == repo),
                  key=lambda f: f["build_id"])


def repos(min_failures: int = 1) -> list[str]:
    counts: dict[str, int] = {}
    for f in load_real()["failures"]:
        counts[f["repo"]] = counts.get(f["repo"], 0) + 1
    return sorted(r for r, n in counts.items() if n >= min_failures)


def log_date(failure: dict) -> str | None:
    """The first date printed in the real log, if any (used as the memory's timestamp)."""
    m = _DATE.search(failure["failure_log"])
    return m.group(0) if m else None


def to_event(failure: dict) -> PipelineEvent:
    kw = ", ".join(failure.get("keywords") or [])
    return PipelineEvent(
        event_id=f"travis-{failure['build_id']}",
        date=log_date(failure) or "",       # no invented dates
        kind="ci",
        title=(f"Travis CI build {failure['build_id']} of {failure['repo']} "
               f"({failure['language']}) failed"),
        outcome="failure",
        service=failure["repo"],
        details=(f"Failure reason from the build log:\n{failure['failure_log']}"
                 + (f"\nKey terms: {kw}" if kw else "")),
    )


def pick_experiment_repos(n: int = 4) -> list[str]:
    """Repositories with a mix of repeated and new failures, from different languages."""
    by_repo: dict[str, list[dict]] = {}
    for f in load_real()["failures"]:
        by_repo.setdefault(f["repo"], []).append(f)
    scored = []
    for repo, items in by_repo.items():
        if len(items) < 8:
            continue
        repeats = sum(f["repeat_of_earlier"] for f in items)
        balance = abs(repeats / len(items) - 0.55)        # close to the real 56% average
        scored.append((balance, repo, items[0]["language"]))
    scored.sort()
    chosen, langs = [], set()
    for _, repo, lang in scored:
        if lang not in langs:
            chosen.append(repo)
            langs.add(lang)
        if len(chosen) == n:
            break
    return chosen
