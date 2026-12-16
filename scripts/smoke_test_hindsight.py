"""Check every connection before the demo: Hindsight memory, the decision model, Groq.

Usage:  python scripts/smoke_test_hindsight.py
Each check runs even if an earlier one fails, and says what to fix.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipelinemind.config import load_settings  # noqa: E402
from pipelinemind.decide import DecisionModel, choice_q  # noqa: E402
from pipelinemind.llm import LLM  # noqa: E402
from pipelinemind.memory import HindsightMemory  # noqa: E402


def explain(exc: Exception, what: str) -> str:
    text = str(exc)
    if "scoped to the inference API" in text:
        return (f"{what}: this key is an INFERENCE key. Create a Hindsight CLOUD key at "
                "ui.hindsight.vectorize.io -> API keys, put it in HINDSIGHT_API_KEY, and move "
                "this key to HINDSIGHT_INFERENCE_API_KEY.")
    if "401" in text or "403" in text or "Unauthorized" in text or "Forbidden" in text:
        return f"{what}: key rejected (401/403). Check the key in .env, or create a new one."
    return f"{what}: {text[:300]}"


s = load_settings()
missing = s.missing()
if missing:
    sys.exit(f"Missing in .env: {', '.join(missing)}")
results = {}

print("1) Hindsight memory (retain -> recall -> reflect)")
try:
    mem = HindsightMemory(s.hindsight_url, s.hindsight_api_key, s.bank_id + "-smoke")
    mem.ensure_bank()
    mem.retain("Smoke test: CREATE INDEX without CONCURRENTLY locked the orders table on 18 Sep.",
               context="connection test", tags=["smoke"])
    print("   retain OK; waiting 10 s for fact extraction...")
    time.sleep(10)
    hits = mem.recall("What went wrong with the orders index?")
    print(f"   recall OK: {len(hits)} memories")
    for h in hits[:3]:
        print("     -", h.text)
    print("   reflect:", mem.reflect("How should we add an index to the orders table?").text[:200])
    results["memory"] = "OK"
except Exception as exc:
    results["memory"] = "FAILED"
    print("   FAILED ->", explain(exc, "Hindsight memory"))

print("2) Hindsight decision model (hs-decide-1-flash)")
try:
    dm = DecisionModel(s.inference_api_key, s.inference_url, s.decision_model)
    t0 = time.time()
    ans = dm.ask("Migration: CREATE INDEX idx ON orders (customer_id); orders has 12M rows.",
                 {"risk": choice_q("How risky is deploying this?",
                                   {"LOW": "safe", "MEDIUM": "needs care", "HIGH": "likely outage"})})
    r = ans["risk"]
    print(f"   OK in {time.time() - t0:.2f} s: {r.choice} {r.probabilities}")
    results["decision model"] = "OK"
except Exception as exc:
    results["decision model"] = "NOT AVAILABLE (the LLM will decide instead)"
    print("   NOT AVAILABLE ->", explain(exc, "Decision model"))

print("3) Groq LLM")
try:
    print("   ", LLM(s.groq_api_key, s.groq_model).complete("Reply with one word.", "Say OK")[:50])
    results["groq"] = "OK"
except Exception as exc:
    results["groq"] = "FAILED"
    print("   FAILED ->", explain(exc, "Groq"))

print("\nSummary:", ", ".join(f"{k}: {v}" for k, v in results.items()))
