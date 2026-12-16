"""PipelineMind agent: a CI/CD memory that learns which changes break things.

Memory flow (Hindsight):
  log_event / log_lesson -> retain   (what happened: builds, deploys, incidents, rules)
  risk_check (PRs)       -> recall   (similar past changes and what they broke)
                         -> retain   (the agent's own review, as experience memory)
  triage (failed logs)   -> recall   (same error seen before? how was it fixed?)
                         -> retain
  ask                    -> reflect  (reasoning over the whole pipeline history)
  playbook               -> mental model "Deployment risk playbook" (auto-refreshed)

Judging vs writing ("the LLM writes, the decision model judges"):
  the Hindsight decision model hs-decide-1-flash makes the typed calls (risk level,
  seen-before, which past failure matches) with probabilities; the Groq LLM writes the
  explanation. If the decision model is unavailable, the LLM makes the call instead.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone

from .memory import Memory, MemoryItem, Reflection

log = logging.getLogger(__name__)

RISK_OPTIONS = {
    "LOW": "Low risk: nothing in the team history matches this change and it breaks no "
           "agreed team rule.",
    "MEDIUM": "Medium risk: touches an area that had problems before, but does not repeat "
              "the same mistake and breaks no team rule.",
    "HIGH": "High risk: breaks an agreed team rule, or repeats the same kind of change that "
            "caused a past failure, outage or rollback.",
}

RISK_SYSTEM = (
    "You are PipelineMind, a senior DevOps engineer reviewing a pull request before it "
    "is merged and deployed. You get the change (title, description, changed files, diff "
    "excerpt) and numbered MEMORIES of the team's past CI runs, deployments, incidents and "
    "agreed rules (may be empty). Judge the deployment risk. Only cite memories that are "
    "truly similar (same files, same kind of change, same error). If there are no "
    "memories, give general best practice and say you have no team history.\n"
    "JSON keys: risk (LOW, MEDIUM or HIGH), summary (2 sentences), "
    "similar (list of {memory: number, why: short reason}), "
    "checks (list of concrete checks to do before merging), "
    "suggestion (one sentence: the safer way to ship this change)."
)

TRIAGE_SYSTEM = (
    "You are PipelineMind, a senior DevOps engineer triaging a failed CI run. You get the "
    "log excerpt, the changed files, and numbered MEMORIES of past failures and fixes "
    "(may be empty). Find the most likely root cause. If a memory shows the same or a "
    "very similar failure, say so and reuse its fix.\n"
    "JSON keys: cause (one sentence), confidence (LOW, MEDIUM or HIGH), "
    "matched (list of {memory: number, why: short reason}), "
    "fix_steps (list of short concrete steps), seen_before (true or false)."
)

GENERIC_SYSTEM = ("You are a senior DevOps engineer. Answer briefly and concretely.")


def _ts(date: str | None) -> datetime | None:
    if not date:
        return None
    return datetime.fromisoformat(date).replace(tzinfo=timezone.utc)


@dataclass
class PipelineEvent:
    event_id: str
    date: str                         # YYYY-MM-DD
    kind: str                         # ci | deploy | incident
    title: str
    outcome: str                      # success | failure | rollback | outage
    service: str = ""
    files: list[str] = field(default_factory=list)
    details: str = ""                 # error excerpt / what happened
    root_cause: str = ""
    fix: str = ""
    duration: str = ""                # e.g. "9 min checkout outage"

    def to_memory_text(self) -> str:
        when = f" on {self.date}" if self.date else ""
        parts = [f"{self.kind.upper()} {self.event_id}{when}: {self.title}."]
        if self.service:
            parts.append(f"Service: {self.service}.")
        if self.files:
            parts.append("Changed files: " + ", ".join(self.files[:25]) + ".")
        parts.append(f"Outcome: {self.outcome}.")
        if self.duration:
            parts.append(f"Impact: {self.duration}.")
        if self.details:
            parts.append(f"What happened: {self.details}")
        if self.root_cause:
            parts.append(f"Root cause: {self.root_cause}")
        if self.fix:
            parts.append(f"Fix: {self.fix}")
        return " ".join(parts)


@dataclass
class ChangeRequest:
    title: str
    files: list[str] = field(default_factory=list)
    description: str = ""
    diff: str = ""


@dataclass
class Cited:
    memory: int | None
    why: str
    text: str = ""


@dataclass
class RiskReview:
    risk: str
    summary: str
    similar: list[Cited] = field(default_factory=list)
    checks: list[str] = field(default_factory=list)
    suggestion: str = ""
    memories: list[MemoryItem] = field(default_factory=list)
    used_memory: bool = True
    risk_probs: dict[str, float] = field(default_factory=dict)
    decided_by: str = "LLM"


@dataclass
class Triage:
    cause: str
    confidence: str
    seen_before: bool = False
    matched: list[Cited] = field(default_factory=list)
    fix_steps: list[str] = field(default_factory=list)
    memories: list[MemoryItem] = field(default_factory=list)
    used_memory: bool = True
    seen_prob: float | None = None
    decided_by: str = "LLM"


def _numbered(memories: list[MemoryItem]) -> str:
    return "\n".join(f"[{i}] ({m.when or 'undated'}) {m.text}"
                     for i, m in enumerate(memories, 1)) or "(no team history available)"


OWN_TAGS = {"review", "triage"}


def split_evidence(memories: list[MemoryItem]) -> tuple[list[MemoryItem], list[MemoryItem]]:
    """Separate real history (evidence) from PipelineMind's own earlier verdicts (opinions).

    The agent's past reviews are kept as experience, but they must never be cited as
    proof: otherwise the agent would just repeat its own earlier answer.
    """
    evidence, own = [], []
    for m in memories:
        mine = (bool(OWN_TAGS & set(m.tags)) or "pipelinemind" in m.text.lower()
                or "pipelinemind agent" in m.context.lower())
        (own if mine else evidence).append(m)
    return evidence, own


def _opinions(own: list[MemoryItem]) -> str:
    if not own:
        return ""
    lines = "\n".join(f"- {m.text[:300]}" for m in own[:5])
    return ("\n\nYOUR OWN EARLIER VERDICTS (opinions, NOT evidence: never cite them, judge "
            f"only from the numbered memories above):\n{lines}")


def _cited(items, memories: list[MemoryItem]) -> list[Cited]:
    out = []
    for c in items or []:
        if not isinstance(c, dict):
            continue
        idx = c.get("memory")
        try:
            idx = int(idx)
        except (TypeError, ValueError):
            idx = None
        text = memories[idx - 1].text if idx and 1 <= idx <= len(memories) else ""
        out.append(Cited(memory=idx, why=str(c.get("why", "")), text=text))
    return out


def _level(value, allowed=("LOW", "MEDIUM", "HIGH"), default="MEDIUM") -> str:
    v = str(value or "").upper()
    return v if v in allowed else default


def _cautious_level(decision) -> str:
    """Call a change LOW only when LOW is more likely than not (above 50%)."""
    level = _level(decision.choice)
    if level == "LOW" and decision.probabilities.get("LOW", 1.0) <= 0.5:
        return "MEDIUM"
    return level


class PipelineAgent:
    def __init__(self, memory: Memory, llm, decider=None):
        self.memory = memory
        self.llm = llm
        self.decider = decider  # Hindsight decision model, optional

    # ---- decision model helpers -------------------------------------------------------
    def _decide_risk(self, change_text: str, memories: list[MemoryItem]):
        if not self.decider:
            return None
        from .decide import choice_q

        state = (f"{change_text}\n\nTEAM HISTORY (past CI runs, deploys, incidents, rules):\n"
                 f"{_numbered(memories)}")
        try:
            ans = self.decider.ask(state, {"risk": choice_q(
                "How risky is it to merge and deploy this change, given the team history?",
                RISK_OPTIONS)})
            return ans.get("risk")
        except Exception as exc:
            log.warning("decision model unavailable, LLM decides: %s", exc)
            return None

    def _decide_match(self, log_excerpt: str, memories: list[MemoryItem]):
        if not self.decider or not memories:
            return None
        from .decide import choice_q

        options = {f"m{i}": m.text[:600] for i, m in enumerate(memories[:12], 1)}
        options["none"] = "None of these: this failure has not been seen before."
        try:
            ans = self.decider.ask(
                f"FAILED CI LOG:\n{log_excerpt[-3000:]}",
                {"match": choice_q("Which past event describes the same failure as this log?",
                                   options)})
            return ans.get("match")
        except Exception as exc:
            log.warning("decision model unavailable, LLM decides: %s", exc)
            return None

    # ---- writing to memory --------------------------------------------------------
    def log_event(self, ev: PipelineEvent) -> None:
        tags = [ev.kind, ev.outcome]
        if ev.outcome != "success":
            tags.append("problem")
        self.memory.retain(
            ev.to_memory_text(),
            context=f"{ev.kind} pipeline event and its outcome",
            tags=tags,
            metadata={"kind": ev.kind, "event_id": ev.event_id, "outcome": ev.outcome,
                      "service": ev.service or None},
            timestamp=_ts(ev.date),
        )

    def log_lesson(self, text: str, date: str | None = None) -> None:
        self.memory.retain(
            f"Team rule / lesson learned: {text}",
            context="rule or lesson the team agreed after a CI/CD problem",
            tags=["lesson"],
            metadata={"kind": "lesson"},
            timestamp=_ts(date),
        )

    # ---- PR risk review ------------------------------------------------------------
    def risk_check(self, change: ChangeRequest, use_memory: bool = True) -> RiskReview:
        memories: list[MemoryItem] = []
        if use_memory:
            query = (f"Past CI failures, deployment incidents and team rules for changes like: "
                     f"{change.title}. Files: {', '.join(change.files[:20])}")
            memories = self.memory.recall(query, budget="mid")
        memories, own = split_evidence(memories)
        change_text = (f"PULL REQUEST: {change.title}\n"
                       f"DESCRIPTION: {change.description[:1500] or '(none)'}\n"
                       f"CHANGED FILES: {', '.join(change.files[:50]) or '(unknown)'}\n"
                       f"DIFF EXCERPT:\n{change.diff[:4000] or '(not provided)'}")
        decision = self._decide_risk(change_text, memories)
        level = _cautious_level(decision) if decision else None
        prompt = f"{change_text}\n\nMEMORIES:\n{_numbered(memories)}{_opinions(own)}"
        if decision:
            prompt += (f"\n\nThe decision model rated the risk {level} "
                       f"(probability {decision.confidence:.2f}). Use this risk level and "
                       "explain why.")
        data = self.llm.complete_json(RISK_SYSTEM, prompt)
        review = RiskReview(
            risk=level if decision else _level(data.get("risk")),
            summary=str(data.get("summary") or data.get("raw", "")),
            similar=_cited(data.get("similar"), memories),
            checks=[str(c) for c in data.get("checks") or []],
            suggestion=str(data.get("suggestion", "")),
            memories=memories,
            used_memory=use_memory,
            risk_probs=decision.probabilities if decision else {},
            decided_by=self.decider.name if decision else "LLM",
        )
        if use_memory:
            self.memory.retain(
                f"PipelineMind risk review of change '{change.title}' "
                f"(files: {', '.join(change.files[:10])}): risk {review.risk}. "
                f"{review.summary} Advice: {review.suggestion}",
                context="PipelineMind agent's own review of a pull request",
                tags=["review"],
                metadata={"kind": "review", "risk": review.risk},
            )
        return review

    # ---- failure triage -------------------------------------------------------------
    def triage(self, log_excerpt: str, files: list[str] | None = None,
               use_memory: bool = True) -> Triage:
        files = files or []
        memories: list[MemoryItem] = []
        if use_memory:
            memories = self.memory.recall(
                f"Past CI failures with this error and how they were fixed: {log_excerpt[-1500:]}",
                budget="mid",
            )
        memories, own = split_evidence(memories)
        match = self._decide_match(log_excerpt, memories)
        prompt = (f"CHANGED FILES: {', '.join(files[:40]) or '(unknown)'}\n"
                  f"LOG EXCERPT:\n{log_excerpt[-5000:]}\n\nMEMORIES:\n{_numbered(memories)}"
                  f"{_opinions(own)}")
        if match and match.choice != "none":
            prompt += (f"\n\nThe decision model says memory [{match.choice[1:]}] is the same "
                       f"failure (probability {match.confidence:.2f}). Reuse its fix if it fits.")
        elif match:
            prompt += "\n\nThe decision model says this failure has not been seen before."
        data = self.llm.complete_json(TRIAGE_SYSTEM, prompt)
        matched = _cited(data.get("matched"), memories)
        seen = bool(data.get("seen_before"))
        if match:
            seen = match.choice != "none"
            if seen and match.choice[1:].isdigit():
                idx = int(match.choice[1:])
                if idx <= len(memories) and not any(c.memory == idx for c in matched):
                    matched.insert(0, Cited(memory=idx, why="decision model match",
                                            text=memories[idx - 1].text))
        tri = Triage(
            cause=str(data.get("cause") or data.get("raw", "")),
            confidence=_level(data.get("confidence")),
            seen_before=seen,
            matched=matched,
            fix_steps=[str(s) for s in data.get("fix_steps") or []],
            memories=memories,
            used_memory=use_memory,
            seen_prob=(1 - match.probabilities.get("none", 0.0)) if match else None,
            decided_by=self.decider.name if match else "LLM",
        )
        if use_memory:
            self.memory.retain(
                f"PipelineMind triage of a failed CI run: likely cause: {tri.cause} "
                f"Suggested fix: {'; '.join(tri.fix_steps[:4])}",
                context="PipelineMind agent's own triage of a failure",
                tags=["triage"],
                metadata={"kind": "triage", "confidence": tri.confidence},
            )
        return tri

    # ---- reasoning over history ----------------------------------------------------
    def ask(self, question: str, use_memory: bool = True) -> Reflection:
        if use_memory:
            return self.memory.reflect(question, budget="mid")
        return Reflection(text=self.llm.complete(GENERIC_SYSTEM, question))

    def playbook(self) -> str | None:
        return self.memory.lessons()
