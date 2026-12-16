"""Helpers that read what GitHub Actions and git know about the current run."""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

ERROR_HINT = re.compile(
    r"(error|exception|traceback|failed|failure|assert|fatal|denied|timeout|not found|"
    r"keyerror|importerror|modulenotfound)", re.IGNORECASE)


def _git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], capture_output=True, text=True,
                              check=True).stdout
    except (subprocess.CalledProcessError, FileNotFoundError):
        return ""


def changed_files(base: str | None) -> list[str]:
    """Files changed versus `base` (e.g. origin/main), or by the last commit."""
    out = _git("diff", "--name-only", f"{base}...HEAD") if base else ""
    if not out:
        out = _git("diff", "--name-only", "HEAD~1", "HEAD")
    return [f for f in out.splitlines() if f.strip()]


def diff_text(base: str | None, limit: int = 6000) -> str:
    out = _git("diff", "--unified=2", f"{base}...HEAD") if base else ""
    if not out:
        out = _git("diff", "--unified=2", "HEAD~1", "HEAD")
    return out[:limit]


def github_event() -> dict:
    path = os.getenv("GITHUB_EVENT_PATH")
    if path and Path(path).exists():
        try:
            return json.loads(Path(path).read_text())
        except json.JSONDecodeError:
            return {}
    return {}


def run_context() -> dict:
    """Repository, branch, commit, PR and run link from the GitHub Actions environment."""
    ev = github_event()
    pr = ev.get("pull_request") or {}
    server = os.getenv("GITHUB_SERVER_URL", "https://github.com")
    repo = os.getenv("GITHUB_REPOSITORY", "local/repo")
    run_id = os.getenv("GITHUB_RUN_ID", "")
    head_commit = (ev.get("head_commit") or {}).get("message", "")
    title = pr.get("title") or (head_commit.splitlines()[0] if head_commit else "") \
        or _git("log", "-1", "--pretty=%s").strip() or "local change"
    return {
        "repo": repo,
        "branch": os.getenv("GITHUB_HEAD_REF") or os.getenv("GITHUB_REF_NAME", "local"),
        "sha": (os.getenv("GITHUB_SHA") or _git("rev-parse", "HEAD").strip())[:7],
        "pr_number": pr.get("number"),
        "title": title,
        "description": pr.get("body") or "",
        "author": (pr.get("user") or {}).get("login") or os.getenv("GITHUB_ACTOR", ""),
        "run_url": f"{server}/{repo}/actions/runs/{run_id}" if run_id else "",
        "event": os.getenv("GITHUB_EVENT_NAME", "local"),
    }


def log_excerpt(path: str | Path, max_lines: int = 60) -> str:
    """Error-looking lines plus the tail of a log file, deduplicated, in order."""
    p = Path(path)
    if not p.exists():
        return ""
    lines = p.read_text(errors="replace").splitlines()
    keep = {i for i, l in enumerate(lines) if ERROR_HINT.search(l)}
    keep |= set(range(max(0, len(lines) - 25), len(lines)))
    picked = [lines[i] for i in sorted(keep)]
    return "\n".join(picked[-max_lines:])
