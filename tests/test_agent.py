"""Agent tests with an offline memory and a fake LLM (no API keys needed)."""
from pathlib import Path

from pipelinemind import cli
from pipelinemind.agent import ChangeRequest, PipelineAgent, PipelineEvent
from pipelinemind.ci import log_excerpt
from pipelinemind.demo import load_demo_history
from pipelinemind.llm import extract_json
from pipelinemind.memory import LocalMemory
from pipelinemind.render import review_markdown, triage_markdown


class FakeLLM:
    """HIGH risk / seen-before when a recalled memory mentions CONCURRENTLY or Decimal."""

    def complete_json(self, system, user):
        lines = [l for l in user.split("MEMORIES:")[1].splitlines() if l.startswith("[")]
        if "PipelineMind, a senior DevOps engineer reviewing" in system:
            hit = next((i for i, l in enumerate(lines, 1) if "CONCURRENTLY" in l), None)
            if hit:
                return {"risk": "HIGH", "summary": "Index without CONCURRENTLY.",
                        "similar": [{"memory": hit, "why": "same lock outage"}],
                        "checks": ["use CONCURRENTLY"], "suggestion": "separate migration"}
            return {"risk": "LOW", "summary": "No history.", "similar": []}
        hit = next((i for i, l in enumerate(lines, 1) if "Decimal" in l), None)
        return {"cause": "float rounding" if hit else "unknown", "confidence": "HIGH",
                "seen_before": bool(hit),
                "matched": [{"memory": hit, "why": "same test"}] if hit else [],
                "fix_steps": ["use Decimal ROUND_HALF_UP"]}

    def complete(self, system, user):
        return "generic"


def agent_with_demo(tmp_path) -> PipelineAgent:
    agent = PipelineAgent(LocalMemory(tmp_path / "m.json"), FakeLLM())
    load_demo_history(agent)
    return agent


def test_demo_history_loads(tmp_path):
    agent = agent_with_demo(tmp_path)
    assert len(agent.memory.items) == 19
    assert agent.playbook()


def test_risky_migration_is_flagged_from_memory(tmp_path):
    agent = agent_with_demo(tmp_path)
    change = ChangeRequest(title="Add index on orders customer_id",
                           files=["migrations/0007_index_orders_customer.sql"],
                           diff="CREATE INDEX idx_orders_customer ON orders (customer_id);")
    r = agent.risk_check(change)
    assert r.risk == "HIGH" and r.similar and "CONCURRENTLY" in r.similar[0].text
    assert "HIGH" in review_markdown(r, "bank")
    assert any("review" in it["tags"] for it in agent.memory.items)  # experience retained


def test_memory_off_gives_generic_review(tmp_path):
    agent = agent_with_demo(tmp_path)
    n = len(agent.memory.items)
    r = agent.risk_check(ChangeRequest(title="index orders CONCURRENTLY"), use_memory=False)
    assert r.risk == "LOW" and not r.memories and len(agent.memory.items) == n


def test_triage_reuses_past_fix(tmp_path):
    agent = agent_with_demo(tmp_path)
    t = agent.triage("FAILED tests/test_shop.py::test_total_with_discount - "
                     "AssertionError: assert Decimal('19.98') == Decimal('19.99') pricing rounding",
                     files=["sample_service/pricing.py"])
    assert t.seen_before and t.matched
    assert "Seen before" in triage_markdown(t, "bank")


def test_event_text_and_tags(tmp_path):
    agent = PipelineAgent(LocalMemory(tmp_path / "m.json"), FakeLLM())
    agent.log_event(PipelineEvent(event_id="X", date="2026-12-01", kind="ci",
                                  title="t", outcome="failure", files=["a.py"]))
    item = agent.memory.items[0]
    assert "problem" in item["tags"] and "Changed files: a.py" in item["text"]


def test_log_excerpt_keeps_errors(tmp_path):
    log = tmp_path / "t.log"
    log.write_text("\n".join([f"line {i}" for i in range(200)] +
                             ["E   AssertionError: boom"] + ["ok"] * 3))
    ex = log_excerpt(log)
    assert "AssertionError" in ex and len(ex.splitlines()) <= 60


def test_cli_never_breaks_ci_without_keys(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    for k in ["GROQ_API_KEY", "HINDSIGHT_API_KEY"]:
        monkeypatch.setenv(k, "")
    assert cli.main(["review", "--out", "r.md"]) == 0
    assert cli.main(["record", "--status", "failure", "--log", "nope.log"]) == 0


def test_json_extraction():
    assert extract_json("<think>x</think>```json\n{\"risk\": \"LOW\"}\n```") == {"risk": "LOW"}


def test_cli_record_failure_writes_triage(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    agent = agent_with_demo(tmp_path)
    monkeypatch.setattr(cli, "build_agent", lambda: agent)
    Path("test.log").write_text("E   AssertionError: assert Decimal('19.98') == "
                                "Decimal('19.99') pricing rounding\n1 failed")
    assert cli.main(["record", "--status", "failure", "--log", "test.log",
                     "--triage-out", "triage.md"]) == 0
    assert "Seen before" in Path("triage.md").read_text(encoding="utf-8")
    assert any("ci" in it["tags"] and it["metadata"]["outcome"] == "failure"
               for it in agent.memory.items)


def test_cli_review_writes_comment(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    agent = agent_with_demo(tmp_path)
    monkeypatch.setattr(cli, "build_agent", lambda: agent)
    assert cli.main(["review", "--out", "review.md"]) == 0
    assert "PipelineMind risk review" in Path("review.md").read_text(encoding="utf-8")


# ---- decision model ("the LLM writes, the decision model judges") -------------------
from pipelinemind.decide import Decision, DecisionModel  # noqa: E402


class FakeDecider:
    name = "hs-decide-1-flash"

    def __init__(self, fail=False):
        self.fail, self.calls = fail, []

    def ask(self, state, questions):
        self.calls.append(questions)
        if self.fail:
            raise RuntimeError("inference down")
        if "risk" in questions:
            return {"risk": Decision("HIGH", 0.91, {"HIGH": 0.91, "MEDIUM": 0.07, "LOW": 0.02})}
        opts = questions["match"]["criteria"]
        label = next((k for k, v in opts.items() if "Decimal" in v), "none")
        return {"match": Decision(label, 0.88, {label: 0.88, "none": 0.12})}


def test_decision_model_decides_risk(tmp_path):
    agent = agent_with_demo(tmp_path)
    agent.decider = FakeDecider()
    r = agent.risk_check(ChangeRequest(title="README typo", files=["README.md"]))
    assert r.risk == "HIGH" and r.decided_by == "hs-decide-1-flash"  # decider overrides LLM
    md = review_markdown(r, "bank")
    assert "decision model" in md and "HIGH 91%" in md


def test_decision_model_failure_falls_back_to_llm(tmp_path):
    agent = agent_with_demo(tmp_path)
    agent.decider = FakeDecider(fail=True)
    r = agent.risk_check(ChangeRequest(title="README typo", files=["README.md"]))
    assert r.decided_by == "LLM" and r.risk in {"LOW", "MEDIUM", "HIGH"}


def test_decision_model_matches_past_failure(tmp_path):
    agent = agent_with_demo(tmp_path)
    agent.decider = FakeDecider()
    t = agent.triage("AssertionError: assert Decimal('19.98') == Decimal('19.99') pricing",
                     files=["sample_service/pricing.py"])
    assert t.seen_before and t.decided_by == "hs-decide-1-flash"
    assert "Decimal" in t.matched[0].text and abs(t.seen_prob - 0.88) < 1e-9


def test_decision_client_parses_system_one_response():
    import httpx

    def handler(request):
        assert request.url.path == "/v1/systemone"
        assert request.headers["Authorization"] == "Bearer hsk_test"
        return httpx.Response(200, json={"model": "hs-decide-1-flash", "answers": {
            "risk": {"type": "choice", "choice": "LOW", "confidence": 0.8,
                     "probabilities": {"LOW": 0.8, "MEDIUM": 0.15, "HIGH": 0.05}}},
            "usage": {"input_tokens": 40, "output_tokens": 0}})

    dm = DecisionModel("hsk_test", "https://inference.hindsight.ai/v1")
    dm.client = httpx.Client(transport=httpx.MockTransport(handler),
                             headers={"Authorization": "Bearer hsk_test"})
    out = dm.ask("state", {"risk": {"type": "choice", "criteria": {"LOW": "", "HIGH": ""}}})
    assert out["risk"].choice == "LOW" and out["risk"].probabilities["HIGH"] == 0.05

