"""Measure the learning curve on REAL CI failures (LogChunks data set).

Replays real failures of a few open-source repositories in time order into a FRESH
Hindsight bank. Before each failure is stored, PipelineMind is asked "seen before?" and
the answer is checked against the data set's ground truth.

Usage:  python scripts/learning_curve.py               (4 repos, ~40 failures, ~5-8 min)
        python scripts/learning_curve.py --repos 2     (quicker)
Result: data/learning_curve_results.json  (shown in the dashboard, tab "Real CI data")
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipelinemind import build_agent  # noqa: E402
from pipelinemind.learning import run_experiment, to_json  # noqa: E402
from pipelinemind.realdata import failures_for, pick_experiment_repos  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "data" / "learning_curve_results.json"

p = argparse.ArgumentParser()
p.add_argument("--repos", type=int, default=4)
p.add_argument("--pause", type=float, default=2.0, help="seconds between failures")
args = p.parse_args()

repos = pick_experiment_repos(args.repos)
failures = sorted((f for r in repos for f in failures_for(r)), key=lambda f: f["build_id"])
bank = f"pipelinemind-curve-{time.strftime('%Y%m%d-%H%M%S')}"
print(f"Repositories: {', '.join(repos)}")
print(f"{len(failures)} real failures, {sum(f['repeat_of_earlier'] for f in failures)} are repeats. "
      f"Fresh bank: {bank}\n")
agent = build_agent(bank_id=bank)


def show(i, n, s):
    mark = "OK " if s.predicted_seen == s.truth_repeat else "MISS"
    print(f"[{i:>2}/{n}] {mark} {s.repo:<35} truth={'repeat' if s.truth_repeat else 'new   '} "
          f"agent={'seen before' if s.predicted_seen else 'new        '} "
          f"(memories {s.memories_recalled}, {s.judge})")


steps = run_experiment(agent, failures, pause=args.pause, progress=show)
result = to_json(steps, repos, bank)
OUT.write_text(json.dumps(result, indent=1), encoding="utf-8")
s = result["summary"]
w, wo = s["with_memory"], s["without_memory"]
print("\n=== Result ===")
print(f"Repeat failures recognised WITHOUT memory: 0 of {s['repeats']} (0%)")
print(f"Repeat failures recognised WITH memory:    {w['repeats_recognised']} of {s['repeats']} "
      f"({(w['repeat_recall'] or 0):.0%}); false 'seen before': {w['false_seen_before']}")
print(f"Recognition, first half -> second half:    {w['repeat_recall_first_half']} -> "
      f"{w['repeat_recall_second_half']}")
print(f"Saved {OUT}")
