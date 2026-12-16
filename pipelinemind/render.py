"""Markdown for pull-request comments."""
from __future__ import annotations

from .agent import RiskReview, Triage

RISK_ICON = {"LOW": "🟢", "MEDIUM": "🟠", "HIGH": "🔴"}


def _memory_footer(used: bool, n: int, bank: str) -> str:
    if not used:
        return "\n<sub>Memory off: generic review.</sub>\n"
    return (f"\n<sub>🧠 PipelineMind · {n} memories recalled from Hindsight bank "
            f"`{bank}` · this review is now remembered too.</sub>\n")


def _probs(p: dict[str, float]) -> str:
    order = [k for k in ("HIGH", "MEDIUM", "LOW") if k in p] or list(p)
    return " · ".join(f"{k} {p[k]:.0%}" for k in order)


def review_markdown(r: RiskReview, bank: str) -> str:
    out = [f"## {RISK_ICON.get(r.risk, '🟠')} PipelineMind risk review: **{r.risk}**", ""]
    if r.risk_probs:
        out += [f"<sub>⚖️ Risk decided by Hindsight decision model `{r.decided_by}`: "
                f"{_probs(r.risk_probs)} · rule: LOW only if above 50%</sub>", ""]
    out += [r.summary, ""]
    if r.similar:
        out.append("**This looks like something that went wrong before:**")
        for c in r.similar:
            out.append(f"- {c.why}")
            if c.text:
                out.append(f"  > {c.text[:400]}")
        out.append("")
    if r.checks:
        out.append("**Before merging:**")
        out += [f"- [ ] {c}" for c in r.checks]
        out.append("")
    if r.suggestion:
        out += [f"**Safer way to ship:** {r.suggestion}", ""]
    out.append(_memory_footer(r.used_memory, len(r.memories), bank))
    return "\n".join(out)


def triage_markdown(t: Triage, bank: str, run_url: str = "") -> str:
    seen = "Seen before ✅" if t.seen_before else "New failure"
    out = [f"## 🛠️ PipelineMind failure triage · {seen} · confidence {t.confidence}", ""]
    if t.seen_prob is not None:
        out += [f"<sub>⚖️ Match decided by Hindsight decision model `{t.decided_by}`: "
                f"seen before {t.seen_prob:.0%}</sub>", ""]
    out += [f"**Likely cause:** {t.cause}", ""]
    if t.matched:
        out.append("**Matches past failures:**")
        for c in t.matched:
            out.append(f"- {c.why}")
            if c.text:
                out.append(f"  > {c.text[:400]}")
        out.append("")
    if t.fix_steps:
        out.append("**Suggested fix:**")
        out += [f"{i}. {s}" for i, s in enumerate(t.fix_steps, 1)]
        out.append("")
    if run_url:
        out += [f"[Full CI log]({run_url})", ""]
    out.append(_memory_footer(t.used_memory, len(t.memories), bank))
    return "\n".join(out)
