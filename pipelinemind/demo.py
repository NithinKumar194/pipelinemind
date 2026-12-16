"""Load the demo pipeline history (fictional company 'ShopFlow') into memory."""
from __future__ import annotations

import json
from pathlib import Path

from .agent import PipelineAgent, PipelineEvent

DEMO_FILE = Path(__file__).resolve().parent.parent / "data" / "demo_history.json"


def load_demo_history(agent: PipelineAgent, path: Path = DEMO_FILE, progress=None) -> int:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    events = [PipelineEvent(**e) for e in data["events"]]
    lessons = data["lessons"]
    total, done = len(events) + len(lessons), 0
    for ev in events:
        agent.log_event(ev)
        done += 1
        if progress:
            progress(done, total, f"{ev.kind} {ev.event_id}")
    for lesson in lessons:
        agent.log_lesson(lesson["text"], date=lesson.get("date"))
        done += 1
        if progress:
            progress(done, total, "lesson")
    return total
