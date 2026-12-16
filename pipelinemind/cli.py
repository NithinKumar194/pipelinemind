"""Command line used by GitHub Actions and by you.

  python -m pipelinemind.cli review  --base origin/main --out review.md
  python -m pipelinemind.cli record  --status failure --log test.log --triage-out triage.md
  python -m pipelinemind.cli triage  --log test.log --out triage.md
  python -m pipelinemind.cli seed
  python -m pipelinemind.cli seed-real --repos 4     (real Travis CI failures, LogChunks)
  python -m pipelinemind.cli ask "Which changes break production most often?"

In CI the commands never fail the build because of PipelineMind itself: if keys are
missing or an API is down they print a warning and exit 0.
"""
from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from . import ci
from .agent import ChangeRequest, PipelineEvent
from .config import load_settings
from .factory import build_agent
from .render import review_markdown, triage_markdown


def _agent_or_none():
    try:
        return build_agent()
    except Exception as exc:
        print(f"::warning::PipelineMind skipped: {exc}")
        return None


def cmd_review(args) -> int:
    agent = _agent_or_none()
    if not agent:
        return 0
    ctx = ci.run_context()
    change = ChangeRequest(title=ctx["title"], description=ctx["description"],
                           files=ci.changed_files(args.base), diff=ci.diff_text(args.base))
    review = agent.risk_check(change)
    md = review_markdown(review, load_settings().bank_id)
    Path(args.out).write_text(md, encoding="utf-8")
    print(md)
    return 0


def cmd_record(args) -> int:
    agent = _agent_or_none()
    if not agent:
        return 0
    ctx = ci.run_context()
    files = ci.changed_files(args.base)
    status = "success" if args.status == "success" else "failure"
    excerpt = ci.log_excerpt(args.log) if status == "failure" else ""
    where = f"PR #{ctx['pr_number']}" if ctx["pr_number"] else f"branch {ctx['branch']}"
    event = PipelineEvent(
        event_id=f"{ctx['repo']}@{ctx['sha']}",
        date=date.today().isoformat(),
        kind="ci",
        title=f"CI run for {where} '{ctx['title']}' by {ctx['author'] or 'unknown'}",
        outcome=status,
        service=ctx["repo"],
        files=files,
        details=(f"Tests failed. Log excerpt:\n{excerpt[-2500:]}" if excerpt
                 else "All tests passed."),
    )
    agent.log_event(event)
    print(f"Retained CI outcome '{status}' for {where} ({len(files)} files).")
    if status == "failure" and args.triage_out:
        tri = agent.triage(excerpt, files=files)
        md = triage_markdown(tri, load_settings().bank_id, ctx["run_url"])
        Path(args.triage_out).write_text(md, encoding="utf-8")
        print(md)
    return 0


def cmd_triage(args) -> int:
    agent = _agent_or_none()
    if not agent:
        return 0
    tri = agent.triage(ci.log_excerpt(args.log), files=ci.changed_files(args.base))
    md = triage_markdown(tri, load_settings().bank_id)
    Path(args.out).write_text(md, encoding="utf-8")
    print(md)
    return 0


def cmd_seed(args) -> int:
    from .demo import load_demo_history

    agent = build_agent()
    n = load_demo_history(agent, progress=lambda d, t, m: print(f"[{d}/{t}] retained {m}"))
    print(f"Done: {n} memories sent to {agent.memory.name}. Hindsight processes them in the "
          "background; wait 1-2 minutes before the demo.")
    return 0


def cmd_seed_real(args) -> int:
    from .realdata import REAL_BANK_ID, failures_for, pick_experiment_repos, to_event

    repos = args.repo or pick_experiment_repos(args.repos)
    agent = build_agent(bank_id=args.bank or REAL_BANK_ID)
    # The newest --hold-out failures of each project are NOT stored: they are the
    # "new" failures you triage live in the demo, so the agent cannot just find itself.
    failures = [f for r in repos for f in failures_for(r)[: -args.hold_out or None]]
    for i, f in enumerate(failures, 1):
        agent.log_event(to_event(f))
        print(f"[{i}/{len(failures)}] retained Travis build {f['build_id']} of {f['repo']}")
    print(f"Done: {len(failures)} REAL failures from {', '.join(repos)} in bank "
          f"'{args.bank or REAL_BANK_ID}'. Source: LogChunks (CC-BY-4.0).")
    return 0


def cmd_ask(args) -> int:
    agent = build_agent()
    ans = agent.ask(" ".join(args.question))
    print(ans.text)
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="pipelinemind", description="CI/CD memory agent")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("review", help="risk review of the current change (PR)")
    r.add_argument("--base", default="origin/main")
    r.add_argument("--out", default="review.md")
    r.set_defaults(func=cmd_review)

    rec = sub.add_parser("record", help="remember this CI run's outcome")
    rec.add_argument("--status", required=True, help="success | failure (from steps.<id>.outcome)")
    rec.add_argument("--log", default="test.log")
    rec.add_argument("--base", default=None)
    rec.add_argument("--triage-out", default=None)
    rec.set_defaults(func=cmd_record)

    t = sub.add_parser("triage", help="triage a failed log")
    t.add_argument("--log", required=True)
    t.add_argument("--base", default=None)
    t.add_argument("--out", default="triage.md")
    t.set_defaults(func=cmd_triage)

    s = sub.add_parser("seed", help="load the demo history")
    s.set_defaults(func=cmd_seed)

    sr = sub.add_parser("seed-real", help="load real CI failures (LogChunks) into a bank")
    sr.add_argument("--repos", type=int, default=4, help="how many repositories to pick")
    sr.add_argument("--repo", action="append", help="a specific repo, e.g. git/git (repeatable)")
    sr.add_argument("--bank", default=None, help="bank id (default pipelinemind-realci)")
    sr.add_argument("--hold-out", type=int, default=3,
                    help="newest failures per project kept back for live triage")
    sr.set_defaults(func=cmd_seed_real)

    a = sub.add_parser("ask", help="ask the pipeline memory")
    a.add_argument("question", nargs="+")
    a.set_defaults(func=cmd_ask)

    args = p.parse_args(argv)
    try:
        return args.func(args)
    except Exception as exc:  # never break CI because of the assistant
        if args.cmd in {"review", "record", "triage"}:
            print(f"::warning::PipelineMind error: {exc}")
            return 0
        raise


if __name__ == "__main__":
    sys.exit(main())
