"""Memory layer.

`HindsightMemory` is the real backend: every CI run, deploy, incident, lesson and
agent review is retained in a Hindsight memory bank, recalled before new
decisions, and consolidated by `reflect` and a mental model
("Deployment risk playbook").

`LocalMemory` is a tiny offline stand-in (keyword search over a JSON file).
It exists only so the code and tests run without API keys. The demo and the
hackathon submission use Hindsight.
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol

log = logging.getLogger(__name__)

BANK_MISSION = (
    "You are the long-term memory of a software team's CI/CD pipeline. Remember every "
    "build, test run, deployment and incident: which files and services changed, what "
    "failed, the exact error, the root cause, how it was fixed and how long it took. "
    "Pay special attention to which kinds of change tend to break things (database "
    "migrations, dependency bumps, config and environment variables, infrastructure, "
    "timing of deploys) and to the rules the team agreed on afterwards."
)

LESSONS_MODEL_NAME = "Deployment risk playbook"
LESSONS_QUERY = (
    "Write the team's deployment risk playbook as short bullet points grouped by change "
    "type (migrations, dependencies, config/env, infrastructure, code, timing): what has "
    "broken before (with dates), the warning signs, and the check or rule that prevents it."
)


@dataclass
class MemoryItem:
    text: str
    type: str = "memory"
    when: str | None = None
    tags: list[str] = field(default_factory=list)
    context: str = ""


@dataclass
class Reflection:
    text: str
    based_on: list[str] = field(default_factory=list)


class Memory(Protocol):
    name: str

    def ensure_bank(self) -> None: ...
    def retain(self, content: str, context: str, tags: list[str] | None = None,
               metadata: dict[str, str] | None = None,
               timestamp: datetime | None = None) -> None: ...
    def recall(self, query: str, budget: str = "mid", max_tokens: int = 3000,
               tags: list[str] | None = None) -> list[MemoryItem]: ...
    def reflect(self, query: str, context: str | None = None,
                budget: str = "mid") -> Reflection: ...
    def lessons(self) -> str | None: ...


def _clean_meta(metadata: dict | None) -> dict[str, str] | None:
    if not metadata:
        return None
    return {str(k): str(v) for k, v in metadata.items() if v is not None}


class HindsightMemory:
    """Hindsight-backed memory (Cloud or self-hosted)."""

    name = "Hindsight"

    def __init__(self, base_url: str, api_key: str | None, bank_id: str):
        from hindsight_client import Hindsight  # imported here so tests don't need it

        self.bank_id = bank_id
        self.client = Hindsight(base_url=base_url, api_key=api_key, timeout=120.0)
        self._lessons_model_id: str | None = None

    # -- setup -----------------------------------------------------------------
    def ensure_bank(self) -> None:
        try:
            self.client.create_bank(
                bank_id=self.bank_id,
                name="PipelineMind - CI/CD memory",
                mission=BANK_MISSION,
            )
        except Exception as exc:  # bank usually exists already
            log.info("create_bank skipped: %s", exc)

    # -- core operations ---------------------------------------------------------
    def retain(self, content, context, tags=None, metadata=None, timestamp=None):
        self.client.retain(
            bank_id=self.bank_id,
            content=content,
            context=context,
            timestamp=timestamp or datetime.now(timezone.utc),
            metadata=_clean_meta(metadata),
            tags=tags,
        )

    def recall(self, query, budget="mid", max_tokens=3000, tags=None):
        res = self.client.recall(
            bank_id=self.bank_id, query=query, budget=budget,
            max_tokens=max_tokens, tags=tags,
        )
        items = []
        for r in res.results or []:
            when = getattr(r, "occurred_start", None) or getattr(r, "mentioned_at", None)
            items.append(MemoryItem(text=r.text, type=getattr(r, "type", None) or "memory",
                                    when=str(when)[:10] if when else None,
                                    tags=list(getattr(r, "tags", None) or []),
                                    context=str(getattr(r, "context", None) or "")))
        return items

    def reflect(self, query, context=None, budget="mid"):
        res = self.client.reflect(bank_id=self.bank_id, query=query,
                                  context=context, budget=budget)
        based_on: list[str] = []
        b = getattr(res, "based_on", None)
        for group in ("memories", "mental_models"):
            for m in (getattr(b, group, None) or []) if b else []:
                text = getattr(m, "text", None) or getattr(m, "content", None) \
                    or getattr(m, "name", None) or str(m)
                based_on.append(str(text))
        return Reflection(text=res.text or "", based_on=based_on)

    # -- consolidated knowledge (mental model) ------------------------------------
    def lessons(self) -> str | None:
        """Content of the 'Lab lessons learned' mental model (created on first use)."""
        try:
            if not self._lessons_model_id:
                listing = self.client.list_mental_models(bank_id=self.bank_id)
                for m in getattr(listing, "items", None) or []:
                    if getattr(m, "name", "") == LESSONS_MODEL_NAME:
                        self._lessons_model_id = m.id
                        break
            if not self._lessons_model_id:
                self.client.create_mental_model(
                    bank_id=self.bank_id,
                    name=LESSONS_MODEL_NAME,
                    source_query=LESSONS_QUERY,
                    trigger={"refresh_after_consolidation": True},
                )
                return None  # built in the background; ready on the next call
            model = self.client.get_mental_model(bank_id=self.bank_id,
                                                 mental_model_id=self._lessons_model_id)
            return getattr(model, "content", None)
        except Exception as exc:
            log.warning("mental model unavailable: %s", exc)
            return None


class LocalMemory:
    """Offline fallback: JSON file + keyword overlap. Development and tests only."""

    name = "Local (offline test mode)"

    def __init__(self, path: str | Path = ".pipelinemind_local.json"):
        self.path = Path(path)
        self.items: list[dict] = json.loads(self.path.read_text()) if self.path.exists() else []

    def ensure_bank(self) -> None:
        pass

    def _save(self) -> None:
        self.path.write_text(json.dumps(self.items, indent=1))

    def retain(self, content, context, tags=None, metadata=None, timestamp=None):
        ts = (timestamp or datetime.now(timezone.utc)).isoformat()
        self.items.append({"text": content, "context": context, "tags": tags or [],
                           "metadata": _clean_meta(metadata) or {}, "when": ts})
        self._save()

    @staticmethod
    def _tokens(text: str) -> set[str]:
        return {t for t in re.findall(r"[a-z0-9_]+", text.lower()) if len(t) > 2}

    def recall(self, query, budget="mid", max_tokens=3000, tags=None):
        q = self._tokens(query)
        scored = []
        for it in self.items:
            if tags and not set(tags) & set(it["tags"]):
                continue
            score = len(q & self._tokens(it["text"]))
            if score:
                scored.append((score, it))
        scored.sort(key=lambda s: -s[0])
        top = scored[: {"low": 4, "mid": 8, "high": 15}.get(budget, 8)]
        return [MemoryItem(text=it["text"], type=it["context"], when=it["when"][:10],
                           tags=list(it["tags"]), context=it["context"]) for _, it in top]

    def reflect(self, query, context=None, budget="mid"):
        hits = self.recall(query, budget=budget)
        text = "\n".join(f"- {h.text}" for h in hits) or "No related memories yet."
        return Reflection(text=f"(offline mode: related memories)\n{text}",
                          based_on=[h.text for h in hits])

    def lessons(self):
        hits = [it["text"] for it in self.items if "lesson" in it["tags"]]
        return "\n".join(f"- {h}" for h in hits) or None
