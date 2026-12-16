"""PipelineMind dashboard.  Run with:  streamlit run app.py"""
from __future__ import annotations

from datetime import date

import streamlit as st

from pipelinemind import ChangeRequest, PipelineEvent, build_agent
from pipelinemind.config import load_settings
from pipelinemind.demo import load_demo_history
from pipelinemind.render import review_markdown, triage_markdown

st.set_page_config(page_title="PipelineMind", page_icon="🧠", layout="wide")

EX_TITLE = "Speed up order history page: add index on orders.customer_id"
EX_FILES = "migrations/0007_index_orders_customer.sql"
EX_DIFF = "+CREATE INDEX idx_orders_customer ON orders (customer_id);"
EX_LOG = """FAILED tests/test_shop.py::test_total_with_discount
E   AssertionError: assert Decimal('19.98') == Decimal('19.99')
E    +  where Decimal('19.98') = order_total([LineItem(sku='TSHIRT', ...)], discount_percent=Decimal('20'))
1 failed, 4 passed in 0.05s"""


@st.cache_resource(show_spinner="Connecting to Hindsight...")
def get_agent():
    return build_agent()


settings = load_settings()
try:
    agent = get_agent()
except Exception as exc:
    st.error(f"Setup problem: {exc}")
    st.stop()

with st.sidebar:
    st.title("🧠 PipelineMind")
    st.caption("Your CI/CD pipeline's long-term memory.")
    use_memory = st.toggle("Use Hindsight memory", value=True,
                           help="Turn off to see the same agent with no memory.")
    st.markdown(f"**Memory:** {agent.memory.name}  \n**Bank:** `{settings.bank_id}`  \n"
                f"**Judge:** `{agent.decider.name if agent.decider else 'LLM only'}` "
                f"(Hindsight decision model)  \n**Writer:** `{settings.groq_model}` (Groq)")
    st.divider()
    if st.button("Load demo history (ShopFlow)"):
        bar = st.progress(0.0, text="Retaining...")
        n = load_demo_history(agent, progress=lambda d, t, m: bar.progress(d / t, text=m))
        st.success(f"{n} memories retained. Hindsight processes them in about a minute.")

t_review, t_triage, t_log, t_ask, t_book, t_real = st.tabs(
    ["🔍 PR risk review", "🛠️ Failure triage", "📝 Log event", "💬 Ask", "📘 Risk playbook",
     "📈 Real CI data & learning curve"])

with t_review:
    st.markdown("Describe a change before merging. PipelineMind checks it against every "
                "build, deploy and incident it remembers. (In GitHub this runs automatically "
                "on every pull request.)")
    title = st.text_input("PR title", EX_TITLE)
    files = st.text_input("Changed files (comma separated)", EX_FILES)
    diff = st.text_area("Diff excerpt (optional)", EX_DIFF, height=90)
    change = ChangeRequest(title=title, files=[f.strip() for f in files.split(",") if f.strip()],
                           diff=diff)
    c1, c2 = st.columns(2)
    if c1.button("Review this change", type="primary"):
        with st.spinner("Recalling similar changes..."):
            st.session_state["rv"] = [("Review", agent.risk_check(change, use_memory))]
    if c2.button("Compare: without vs with memory"):
        with st.spinner("Running both..."):
            st.session_state["rv"] = [("Without memory", agent.risk_check(change, False)),
                                      ("With Hindsight memory", agent.risk_check(change, True))]
    results = st.session_state.get("rv", [])
    if results:
        for col, (label, rv) in zip(st.columns(len(results)), results):
            with col:
                st.subheader(label)
                st.markdown(review_markdown(rv, settings.bank_id))

with t_triage:
    st.markdown("Paste a failed CI log. PipelineMind checks whether this failure happened "
                "before and how it was fixed.")
    log_text = st.text_area("Failed log excerpt", EX_LOG, height=160)
    tfiles = st.text_input("Changed files", "sample_service/pricing.py", key="tfiles")
    if st.button("Triage", type="primary"):
        with st.spinner("Searching past failures..."):
            tri = agent.triage(log_text, [f.strip() for f in tfiles.split(",") if f.strip()],
                               use_memory=use_memory)
        st.markdown(triage_markdown(tri, settings.bank_id))

with t_log:
    st.markdown("Record a deploy, incident or CI result, **especially failures**.")
    with st.form("log", clear_on_submit=True):
        a, b, c = st.columns(3)
        ev_id = a.text_input("ID", "DEP-200")
        ev_date = b.date_input("Date", date.today())
        kind = c.selectbox("Type", ["deploy", "incident", "ci"])
        ev_title = st.text_input("What was shipped", "Enable new checkout flow for 10% of users")
        outcome = a.selectbox("Outcome", ["success", "failure", "rollback", "outage"])
        service = b.text_input("Service", "orders-api")
        ev_files = c.text_input("Files", "sample_service/orders.py")
        details = st.text_area("What happened / error", "")
        root = st.text_input("Root cause", "")
        fix = st.text_input("Fix", "")
        if st.form_submit_button("Retain in memory", type="primary"):
            agent.log_event(PipelineEvent(
                event_id=ev_id, date=ev_date.isoformat(), kind=kind, title=ev_title,
                outcome=outcome, service=service,
                files=[f.strip() for f in ev_files.split(",") if f.strip()],
                details=details, root_cause=root, fix=fix))
            st.success(f"{ev_id} retained. It will be used from the next review.")
    lesson = st.text_input("Or record a team rule",
                           "Feature flags for checkout start at 1% and need a dashboard alert.")
    if st.button("Retain rule"):
        agent.log_lesson(lesson)
        st.success("Rule retained.")

with t_ask:
    q = st.text_input("Ask the pipeline memory",
                      "Which kinds of change have caused outages, and what rule prevents each?")
    if st.button("Ask", type="primary"):
        with st.spinner("Hindsight is reflecting over the pipeline history..."):
            ans = agent.ask(q, use_memory=use_memory)
        st.markdown(ans.text)
        if ans.based_on:
            with st.expander(f"Based on {len(ans.based_on)} memories"):
                for b_ in ans.based_on:
                    st.markdown(f"- {b_}")

with t_book:
    st.markdown("A Hindsight **mental model** that refreshes itself after new memories "
                "are consolidated: the team's living deployment risk playbook.")
    if st.button("Show playbook"):
        with st.spinner("Reading..."):
            content = agent.playbook()
        if content:
            st.markdown(content)
        else:
            st.info("The playbook is being built in the background. Try again in a minute.")

with t_real:
    import json
    import time
    from pathlib import Path

    import pandas as pd

    from pipelinemind.learning import curve, run_experiment, summarize
    from pipelinemind.realdata import (REAL_BANK_ID, failures_for, load_real,
                                       pick_experiment_repos)

    real = load_real()
    sm = real["summary"]
    st.markdown("**Real data, not made up:** "
                f"{sm['failures']} real Travis CI build failures from {sm['repositories']} "
                "open-source GitHub projects (git, electron, jekyll, PowerShell...), each with the "
                "hand-labelled part of the log that explains the failure.  \n"
                f"**{sm['repeat_share']:.0%} of them repeat an earlier failure of the same "
                "project.** A pipeline with no memory re-debugs every one of them from zero.")
    st.caption("Source: LogChunks (Brandt, Panichella, Beller, 2020), "
               "doi:10.5281/zenodo.3632351, CC-BY-4.0.")

    st.subheader("1. Learning curve: does the agent get better as it remembers more?")
    res_file = Path("data/learning_curve_results.json")
    if res_file.exists():
        res = json.loads(res_file.read_text(encoding="utf-8"))
        s_ = res["summary"]
        w_ = s_["with_memory"]
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Real failures replayed", s_["failures"])
        c2.metric("Repeats recognised, no memory", f"0 / {s_['repeats']}")
        c3.metric("Repeats recognised, Hindsight", f"{w_['repeats_recognised']} / {s_['repeats']}",
                  f"{(w_['repeat_recall'] or 0):.0%}")
        c4.metric("False 'seen before'", w_["false_seen_before"])
        df = pd.DataFrame(res["curve"]).set_index("step")[
            ["recognised_with_memory", "recognised_without_memory"]]
        df.columns = ["With Hindsight memory", "Without memory"]
        st.line_chart(df, y_label="share of repeat failures recognised",
                      x_label="real failures seen so far")
        st.caption(f"Repositories: {', '.join(res['repos'])}. First half -> second half: "
                   f"{w_['repeat_recall_first_half']} -> {w_['repeat_recall_second_half']}. "
                   "Produced by scripts/learning_curve.py on a fresh Hindsight bank.")
    else:
        st.info("No saved result yet. Run `python scripts/learning_curve.py` once "
                "(5-8 minutes), or the short live run below.")

    with st.expander("Run a short live experiment here (2 repositories, ~20 real failures)"):
        if st.button("Run live learning-curve experiment"):
            repos_ = pick_experiment_repos(2)
            fails = sorted((f for r in repos_ for f in failures_for(r)),
                           key=lambda f: f["build_id"])
            bank_ = f"pipelinemind-curve-{time.strftime('%Y%m%d-%H%M%S')}"
            live_agent = build_agent(bank_id=bank_)
            bar = st.progress(0.0)
            log_box = st.empty()
            lines = []

            def _prog(i, n, step):
                ok = "✅" if step.predicted_seen == step.truth_repeat else "❌"
                lines.append(f"{ok} {step.repo} build {step.build_id}: truth "
                             f"{'repeat' if step.truth_repeat else 'new'}, agent "
                             f"{'seen before' if step.predicted_seen else 'new'}")
                bar.progress(i / n, text=f"{i}/{n}")
                log_box.code("\n".join(lines[-8:]))

            steps_ = run_experiment(live_agent, fails, pause=1.5, progress=_prog)
            ls = summarize(steps_)
            st.success(f"Recognised {ls['with_memory']['repeats_recognised']} of "
                       f"{ls['repeats']} repeat failures with memory (0 without).")
            df2 = pd.DataFrame(curve(steps_)).set_index("step")[
                ["recognised_with_memory", "recognised_without_memory"]]
            df2.columns = ["With Hindsight memory", "Without memory"]
            st.line_chart(df2)

    st.subheader("2. Triage a real failure")
    st.markdown(f"Load real failures into the bank `{REAL_BANK_ID}` first: "
                "`python -m pipelinemind.cli seed-real`. Then pick a later failure of the "
                "same project and see whether PipelineMind recognises it. The 3 newest failures of each "
                "project are held back (never stored), so the agent cannot simply find itself.")
    repo_pick = st.selectbox("Project", pick_experiment_repos(4))
    fl = failures_for(repo_pick)[-3:]
    idx = st.selectbox("Failure", range(len(fl)), format_func=lambda i: (
        f"build {fl[i]['build_id']} ({'repeat' if fl[i]['repeat_of_earlier'] else 'new'} "
        "per data set)"))
    st.code(fl[idx]["failure_log"][:1500])
    if st.button("Triage this real failure"):
        real_agent = build_agent(bank_id=REAL_BANK_ID)
        with st.spinner("Recalling similar real failures..."):
            tri = real_agent.triage(fl[idx]["failure_log"], use_memory=use_memory)
        st.markdown(triage_markdown(tri, REAL_BANK_ID))
