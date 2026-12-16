"""LLM access through Groq's OpenAI-compatible API, with retries and robust JSON parsing.

No function calling is used on purpose: the hackathon notes warn that some models
return function-calling errors, so the agent asks for plain JSON and parses it
defensively.
"""
from __future__ import annotations

import json
import re
import time

GROQ_BASE_URL = "https://api.groq.com/openai/v1"

_THINK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


def strip_thinking(text: str) -> str:
    """Remove <think>...</think> blocks that reasoning models (e.g. qwen3) may emit."""
    return _THINK.sub("", text or "").strip()


def extract_json(text: str) -> dict | None:
    """Return the first JSON object found in text, or None."""
    text = strip_thinking(text)
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    candidates = [fenced.group(1)] if fenced else []
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        candidates.append(text[start:end + 1])
    for c in candidates:
        try:
            obj = json.loads(c)
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            continue
    return None


class LLM:
    def __init__(self, api_key: str, model: str):
        from openai import OpenAI

        self.model = model
        self.client = OpenAI(api_key=api_key, base_url=GROQ_BASE_URL)

    def complete(self, system: str, user: str, temperature: float = 0.2,
                 max_tokens: int = 1500) -> str:
        last_err: Exception | None = None
        for attempt in range(3):
            try:
                resp = self.client.chat.completions.create(
                    model=self.model,
                    messages=[{"role": "system", "content": system},
                              {"role": "user", "content": user}],
                    temperature=temperature,
                    max_tokens=max_tokens,
                )
                return strip_thinking(resp.choices[0].message.content or "")
            except Exception as exc:  # rate limits, network
                last_err = exc
                time.sleep(1.5 * (attempt + 1))
        raise RuntimeError(f"LLM call failed after 3 attempts: {last_err}")

    def complete_json(self, system: str, user: str) -> dict:
        text = self.complete(system + "\nReply with ONE valid JSON object only.", user)
        data = extract_json(text)
        if data is None:
            text = self.complete(system + "\nYour last reply was not valid JSON. "
                                 "Reply with ONE valid JSON object only, no prose.", user)
            data = extract_json(text)
        return data if data is not None else {"raw": text}
