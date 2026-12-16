"""Settings from environment variables or a .env file.

Empty values count as missing, because GitHub Actions passes unset secrets as "".
"""
from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

DEFAULT_HINDSIGHT_URL = "https://api.hindsight.vectorize.io"


def _env(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name)
    return value.strip() if value and value.strip() else default


@dataclass(frozen=True)
class Settings:
    hindsight_url: str
    hindsight_api_key: str | None
    bank_id: str
    groq_api_key: str | None
    groq_model: str
    memory_backend: str  # "hindsight" | "local"
    inference_api_key: str | None = None
    inference_url: str = "https://inference.hindsight.ai"
    decision_model: str = "hs-decide-1-flash"
    use_decision_model: bool = True

    def missing(self) -> list[str]:
        """Names of required keys that are not set."""
        out = []
        if not self.groq_api_key:
            out.append("GROQ_API_KEY")
        if self.memory_backend == "hindsight" and not self.hindsight_api_key \
                and "localhost" not in self.hindsight_url:
            out.append("HINDSIGHT_API_KEY")
        return out


def load_settings() -> Settings:
    load_dotenv()
    return Settings(
        hindsight_url=_env("HINDSIGHT_BASE_URL", DEFAULT_HINDSIGHT_URL),
        hindsight_api_key=_env("HINDSIGHT_API_KEY"),
        bank_id=_env("PIPELINEMIND_BANK_ID", "pipelinemind-shopflow"),
        groq_api_key=_env("GROQ_API_KEY"),
        groq_model=_env("GROQ_MODEL", "openai/gpt-oss-120b"),
        memory_backend=(_env("PIPELINEMIND_MEMORY", "hindsight") or "hindsight").lower(),
        # Inference (decision model) may use its own key; falls back to the Cloud key.
        inference_api_key=_env("HINDSIGHT_INFERENCE_API_KEY") or _env("HINDSIGHT_API_KEY"),
        inference_url=_env("HINDSIGHT_INFERENCE_URL", "https://inference.hindsight.ai"),
        decision_model=_env("HINDSIGHT_DECISION_MODEL", "hs-decide-1-flash"),
        use_decision_model=(_env("PIPELINEMIND_DECISION_MODEL", "on") or "on").lower()
        not in {"off", "0", "false", "no"},
    )
