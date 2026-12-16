"""Build the agent from settings."""
from __future__ import annotations

from .agent import PipelineAgent
from .config import Settings, load_settings
from .decide import DecisionModel
from .llm import LLM
from .memory import HindsightMemory, LocalMemory


def build_agent(settings: Settings | None = None, bank_id: str | None = None) -> PipelineAgent:
    """bank_id overrides the bank from settings (e.g. a separate bank for real data)."""
    s = settings or load_settings()
    missing = s.missing()
    if missing:
        raise RuntimeError(f"Missing in .env or CI secrets: {', '.join(missing)}")
    if s.memory_backend == "local":
        memory = LocalMemory(".pipelinemind_local.json")
    else:
        memory = HindsightMemory(s.hindsight_url, s.hindsight_api_key, bank_id or s.bank_id)
    memory.ensure_bank()
    decider = None
    if s.use_decision_model and s.inference_api_key:
        decider = DecisionModel(s.inference_api_key, s.inference_url, s.decision_model)
    return PipelineAgent(memory, LLM(s.groq_api_key, s.groq_model), decider)
