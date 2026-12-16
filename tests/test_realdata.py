"""Real-data and learning-curve tests (offline: LocalMemory + a fake judge)."""
import re

from pipelinemind import cli
from pipelinemind.agent import PipelineAgent
from pipelinemind.learning import curve, run_experiment, summarize
from pipelinemind.memory import LocalMemory
from pipelinemind.realdata import (failures_for, load_real, log_date, pick_experiment_repos,
                                   repos, to_event)


class SeenJudge:
    """LLM stand-in: 'seen before' when a recalled memory shares most error words."""

    def complete_json(self, system, user):
        new = set(re.findall(r"[a-z_]{4,}", user.split("PAST:")[0].lower()))
        past = user.split("PAST:")[1].split("\n[")
        for p in past:
            words = set(re.findall(r"[a-z_]{4,}", p.lower()))
            if new and len(new & words) / len(new) > 0.6:
                return {"seen_before": True, "memory": 1}
        return {"seen_before": False, "memory": None}

    def complete(self, system, user):
        return ""


def test_real_dataset_is_bundled_and_attributed():
    data = load_real()
    assert data["summary"]["failures"] == 797
    assert data["summary"]["repositories"] == 80
    assert "CC-BY-4.0" in data["source"] and "zenodo" in data["source"]
    assert len(repos()) == 80
    f = data["failures"][0]
    assert {"repo", "build_id", "failure_log", "repeat_of_earlier"} <= f.keys()
    assert "\x1b[" not in f["failure_log"]


def test_failures_are_in_time_order_and_first_is_never_a_repeat():
    for repo in repos(8)[:10]:
        fl = failures_for(repo)
        assert [f["build_id"] for f in fl] == sorted(f["build_id"] for f in fl)
        assert fl[0]["repeat_of_earlier"] is False


def test_real_failure_becomes_memory_text():
    f = failures_for("git/git")[0]
    ev = to_event(f)
    text = ev.to_memory_text()
    assert "git/git" in text and "failure" in text and str(f["build_id"]) in text
    assert log_date({"failure_log": "at 2019-07-08 22:26"}) == "2019-07-08"


def test_learning_curve_with_memory_beats_no_memory(tmp_path):
    agent = PipelineAgent(LocalMemory(tmp_path / "m.json"), SeenJudge())
    picked = pick_experiment_repos(2)
    assert len(picked) == 2
    fails = sorted((f for r in picked for f in failures_for(r)), key=lambda f: f["build_id"])
    steps = run_experiment(agent, fails)
    s = summarize(steps)
    assert s["failures"] == len(fails) and s["repeats"] > 0
    assert s["with_memory"]["repeats_recognised"] > 0        # memory finds real repeats
    assert s["without_memory"]["repeats_recognised"] == 0
    assert len(agent.memory.items) == len(fails)              # every failure was retained
    assert curve(steps)[-1]["recognised_with_memory"] == s["with_memory"]["repeat_recall"]


def test_cli_seed_real_holds_back_newest(tmp_path, monkeypatch):
    mem = LocalMemory(tmp_path / "m.json")
    monkeypatch.setattr(cli, "build_agent",
                        lambda bank_id=None: PipelineAgent(mem, SeenJudge()))
    assert cli.main(["seed-real", "--repo", "git/git", "--hold-out", "3"]) == 0
    assert len(mem.items) == len(failures_for("git/git")) - 3
