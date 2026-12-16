"""Hindsight decision model (hs-decide-1-flash) via the System One API.

"The LLM writes, the decision model judges."  PipelineMind uses the decision model for
the typed judgements (risk level, seen-before, which past failure matches) and the LLM
only to write the explanation. Decisions come back with a probability for every option,
in well under a second, at a fraction of an LLM call's cost.

Endpoint: POST {base}/v1/systemone, authenticated with the same Hindsight API key.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

DEFAULT_INFERENCE_URL = "https://inference.hindsight.ai"
DEFAULT_DECISION_MODEL = "hs-decide-1-flash"


@dataclass
class Decision:
    choice: str
    confidence: float
    probabilities: dict[str, float] = field(default_factory=dict)


class DecisionModel:
    name = DEFAULT_DECISION_MODEL

    def __init__(self, api_key: str, base_url: str = DEFAULT_INFERENCE_URL,
                 model: str = DEFAULT_DECISION_MODEL, timeout: float = 20.0):
        import httpx  # installed with the openai package

        self.model = model
        self.name = model
        self.url = base_url.rstrip("/").removesuffix("/v1") + "/v1/systemone"
        self.client = httpx.Client(timeout=timeout,
                                   headers={"Authorization": f"Bearer {api_key}",
                                            "Content-Type": "application/json"})

    def ask(self, state: str | dict, questions: dict) -> dict[str, Decision]:
        """Send typed `choice` questions about `state`; return one Decision per question."""
        body = {"model": self.model, "state": state, "questions": questions}
        resp = None
        for attempt in range(3):
            resp = self.client.post(self.url, json=body)
            if resp.status_code == 429:  # busy: honour Retry-After, briefly
                time.sleep(min(float(resp.headers.get("Retry-After", 1)), 5.0))
                continue
            break
        resp.raise_for_status()
        answers = resp.json().get("answers", {})
        out = {}
        for qid, ans in answers.items():
            probs = {str(k): float(v) for k, v in (ans.get("probabilities") or {}).items()}
            choice = ans.get("choice") or (max(probs, key=probs.get) if probs else "")
            conf = ans.get("confidence")
            out[qid] = Decision(choice=str(choice),
                                confidence=float(conf if conf is not None
                                                 else probs.get(choice, 0.0)),
                                probabilities=probs)
        return out


def choice_q(instructions: str, options: dict[str, str]) -> dict:
    """Build a `choice` question: options map label -> option text."""
    return {"type": "choice", "instructions": instructions, "criteria": options}
