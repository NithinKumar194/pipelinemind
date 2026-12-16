"""Learning-curve experiment on real CI failures.

Replays real build failures in time order, as if they happened today. For each failure,
BEFORE it is stored, PipelineMind is asked: "have we seen this failure before?" The answer
is checked against the data set's ground truth (does it repeat an earlier failure of the
same repository?). Then the failure is retained, and the next one comes.

Without memory the agent can never recognise a repeat. With Hindsight memory, the share of
repeats it recognises should grow as the bank fills up: that is the learning curve.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone
from dataclasses import asdict, dataclass

from .agent import PipelineAgent
from .realdata import log_date, to_event

SEEN_SYSTEM = ("You check CI failures. Given a failed build log and numbered past failures, "
               "answer whether the SAME failure (same error cause) happened before. "
               'JSON: {"seen_before": true or false, "memory": number or null}')


@dataclass
class Step:
    step: int
    repo: str
    build_id: int
    truth_repeat: bool
    predicted_seen: bool
    memories_recalled: int
    judge: str


def judge_seen(agent: PipelineAgent, log: str, memories) -> tuple[bool, str]:
    if not memories:
        return False, "empty memory"
    match = agent._decide_match(log, memories)
    if match is not None:
        return match.choice != "none", "decision model"
    numbered = "\n".join(f"[{i}] {m.text[:500]}" for i, m in enumerate(memories, 1))
    data = agent.llm.complete_json(SEEN_SYSTEM, f"NEW FAILURE:\n{log[-2000:]}\n\nPAST:\n{numbered}")
    return bool(data.get("seen_before")), "LLM"


def _when(failure: dict) -> datetime | None:
    d = log_date(failure)
    return datetime.fromisoformat(d).replace(tzinfo=timezone.utc) if d else None


def run_experiment(agent: PipelineAgent, failures: list[dict], pause: float = 0.0,
                   progress=None) -> list[Step]:
    """failures: in the order they should be replayed (oldest first)."""
    steps: list[Step] = []
    for i, f in enumerate(failures, 1):
        log = f["failure_log"]
        memories = agent.memory.recall(
            f"Past CI build failures of {f['repo']} with this error: {log[-1200:]}", budget="mid")
        seen, judge = judge_seen(agent, log, memories)
        steps.append(Step(i, f["repo"], f["build_id"], bool(f["repeat_of_earlier"]), seen,
                          len(memories), judge))
        ev = to_event(f)
        agent.memory.retain(ev.to_memory_text(), context="real CI build failure (LogChunks)",
                            tags=["ci", "failure", "real-data"],
                            metadata={"repo": f["repo"], "build_id": str(f["build_id"])},
                            timestamp=_when(f))
        if progress:
            progress(i, len(failures), steps[-1])
        if pause:
            time.sleep(pause)
    return steps


def summarize(steps: list[Step]) -> dict:
    rep = [s for s in steps if s.truth_repeat]
    new = [s for s in steps if not s.truth_repeat]
    tp = sum(s.predicted_seen for s in rep)
    fp = sum(s.predicted_seen for s in new)
    correct = tp + (len(new) - fp)
    half = len(steps) // 2
    first, second = steps[:half], steps[half:]

    def recog(part):
        r = [s for s in part if s.truth_repeat]
        return round(sum(s.predicted_seen for s in r) / len(r), 3) if r else None

    return {
        "failures": len(steps),
        "repeats": len(rep),
        "with_memory": {
            "repeats_recognised": tp,
            "repeat_recall": round(tp / len(rep), 3) if rep else None,
            "false_seen_before": fp,
            "precision": round(tp / (tp + fp), 3) if (tp + fp) else None,
            "accuracy": round(correct / len(steps), 3) if steps else None,
            "repeat_recall_first_half": recog(first),
            "repeat_recall_second_half": recog(second),
        },
        "without_memory": {
            "repeats_recognised": 0,
            "repeat_recall": 0.0,
            "accuracy": round(len(new) / len(steps), 3) if steps else None,
        },
    }


def curve(steps: list[Step]) -> list[dict]:
    """Cumulative repeat-recognition rate after each step (for the chart)."""
    out, rep, hit = [], 0, 0
    for s in steps:
        if s.truth_repeat:
            rep += 1
            hit += s.predicted_seen
        out.append({"step": s.step, "repeats_so_far": rep,
                    "recognised_with_memory": round(hit / rep, 3) if rep else 0.0,
                    "recognised_without_memory": 0.0})
    return out


def to_json(steps: list[Step], repos: list[str], bank: str) -> dict:
    return {"repos": repos, "bank": bank, "summary": summarize(steps), "curve": curve(steps),
            "steps": [asdict(s) for s in steps]}
