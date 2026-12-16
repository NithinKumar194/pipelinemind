# 🧠 PipelineMind: your CI/CD pipeline's long-term memory

**PipelineMind is a DevOps agent that remembers every build, deploy and incident, and warns you on the pull request when a change looks like something that broke production before.**

It runs **live inside GitHub Actions**. Every PR gets a risk review grounded in your team's own history, every CI run is remembered, and every failure is triaged against past fixes. Memory is powered by [Hindsight](https://github.com/vectorize-io/hindsight) by Vectorize.

> Built for the *AI Agents That Learn Using Hindsight* hackathon · Category: Engineering & DevOps → **DevOps Pipeline Agent**

---

## The problem
Production incidents repeat. The same team that lost 9 minutes of checkout to a table-locking migration in September merges another unsafe migration in December, because the lesson lives in a closed Slack thread and one engineer's head. CI tools show *this* run's logs; none of them remember *what happened last time*.

## What PipelineMind does
| When | What PipelineMind does | Hindsight |
|---|---|---|
| A PR is opened | Posts a **risk review** (🟢 LOW / 🟠 MEDIUM / 🔴 HIGH) citing the past incidents it resembles, a pre-merge checklist, and a safer way to ship | `recall` → LLM → `retain` (its own review) |
| Tests fail | Posts a **failure triage**: "seen before ✅", root cause, and the fix that worked last time | `recall` → LLM → `retain` |
| Every CI run | **Remembers** the outcome, changed files and error excerpt | `retain` |
| Anytime | Answers "which changes cause our outages?" | `reflect` |
| Continuously | Keeps a self-updating **deployment risk playbook** | mental model + `refresh_after_consolidation` |
| Every judgement | Risk level and "seen before?" are decided by **hs-decide-1-flash** with probabilities; the LLM only writes the explanation | Hindsight Inference `/v1/systemone` |

**The LLM writes, the decision model judges.** Following Hindsight's own design, typed decisions (LOW/MEDIUM/HIGH, which past failure matches) go to Hindsight's decision model, which is fast, cheap and gives calibrated probabilities shown in the PR comment. Groq writes the human-readable review. If the decision model is unavailable, the LLM makes the call, so the pipeline never breaks.

**Without memory**, an index migration gets "looks fine". **With memory**: *"🔴 HIGH: this is the same pattern as DEP-114 (18 Sep), where CREATE INDEX without CONCURRENTLY blocked checkout for 4 minutes."*

## Architecture
```mermaid
flowchart LR
    PR[Pull request] --> GA[GitHub Actions]
    GA -->|review| PM[PipelineMind CLI]
    GA -->|pytest| T[Tests]
    T -->|outcome + log| PM
    PM <-->|retain · recall · reflect| H[(Hindsight memory bank)]
    PM -->|typed questions| DM[hs-decide-1-flash<br/>decision model]
    PM -->|prompt + memories| G[Groq LLM]
    PM -->|risk review / triage| C[PR comment]
    D[Streamlit dashboard] <--> PM
```
- **World memory:** builds, deploys, incidents, team rules.
- **Experience memory:** PipelineMind's own reviews and triages.
- **Consolidated knowledge:** the *Deployment risk playbook* mental model.
- **Safe by design:** PipelineMind never fails your build. If keys are missing or an API is down, it warns and CI continues.

## Repository layout
```
.github/workflows/pipelinemind.yml   CI: risk review → tests → remember → triage
pipelinemind/                        the agent
  agent.py      risk_check, triage, log_event, ask, playbook
  memory.py     Hindsight backend (retain/recall/reflect/mental model) + offline test backend
  llm.py        Groq client with retries and JSON parsing (no function calling)
  decide.py     Hindsight decision model client (System One API)
  ci.py         reads git diff, GitHub event and logs
  cli.py        commands used by CI: review, record, triage, seed, seed-real, ask
  render.py     PR comment markdown
  realdata.py   797 REAL CI failures (LogChunks) -> pipeline memories
  learning.py   learning-curve experiment: replay real failures, measure recognition
app.py                               Streamlit dashboard (demo UI)
sample_service/  migrations/         demo "ShopFlow" app that CI tests
data/demo_history.json               fictional pipeline history for the live PR demo
data/real_ci_failures.json           real Travis CI failures, 80 open-source repos (CC-BY-4.0)
data/learning_curve_results.json     saved result of scripts/learning_curve.py
scripts/smoke_test_hindsight.py      connection check
scripts/learning_curve.py            measure the learning curve on real failures
scripts/build_real_dataset.py        rebuild the real data file from the public source
docs/REQUIREMENTS_CHECK.md           hackathon brief vs what is built
docs/                                setup guide, demo script, hackathon playbook
tests/                               24 tests, no API keys needed
```

## Quick start
Full step-by-step instructions (Windows) are in **[docs/SETUP_GUIDE.md](docs/SETUP_GUIDE.md)**.
```bash
pip install -r requirements.txt
cp .env.example .env                      # add HINDSIGHT_API_KEY and GROQ_API_KEY
python scripts/smoke_test_hindsight.py    # retain → recall → reflect works?
python -m pipelinemind.cli seed           # load the demo history
streamlit run app.py                      # dashboard
pytest                                    # tests (offline)
```
On GitHub, add `HINDSIGHT_API_KEY` and `GROQ_API_KEY` as **repository secrets**, then open a PR.

## Demo
See **[docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md)**: three live pull requests (a risky migration, a pricing bug, a harmless docs change) and the memory-on/off comparison.

## Real data and the learning curve
PipelineMind is evaluated on **797 real CI build failures** from 80 open-source GitHub
projects (git, electron, jekyll, PowerShell, ripgrep...), taken from the public
**LogChunks** data set. Each failure has the hand-labelled part of the build log that
explains why it failed. In this data, **56% of failures repeat an earlier failure of the same
project**: exactly the work a pipeline without memory repeats.

`scripts/learning_curve.py` replays real failures in time order into a fresh Hindsight bank.
Before each failure is stored, PipelineMind is asked "have we seen this before?", and the
answer is checked against the data set. Without memory it can never recognise a repeat;
with Hindsight the recognition rate is plotted as memory grows (dashboard tab
"📈 Real CI data & learning curve").
```bash
python scripts/learning_curve.py            # ~40 real failures, 5-8 minutes
python -m pipelinemind.cli seed-real        # load real failures for live triage
```
Details: **[docs/REAL_DATA.md](docs/REAL_DATA.md)**.

## Data and honesty
- `data/real_ci_failures.json`: real, public data. LogChunks (Brandt, Panichella, Beller,
  2020), https://doi.org/10.5281/zenodo.3632351, licence CC-BY-4.0. Logs are cleaned
  (colour codes removed, long chunks shortened); nothing else is changed.
- `data/demo_history.json`: a **fictional** company ("ShopFlow") used for the live PR demo,
  because a real pull request needs a repository we control.
- No employer or private data is used.

## Roadmap
Deploy-tool hooks (Argo CD, Kubernetes events), PagerDuty incident import, per-service banks, a Slack summary of the weekly playbook.

## License
MIT
