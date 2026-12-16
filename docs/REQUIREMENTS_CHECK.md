# Hackathon brief vs PipelineMind (re-checked against the official problem statement)

## Required
| Brief says | Status | Proof in the repo / what you still do |
|---|---|---|
| Build with **Hindsight** | ✅ Done | `pipelinemind/memory.py`: retain, recall, reflect, mental model. Cloud bank `pipelinemind-shopflow` (+ `pipelinemind-realci`). |
| **Download and use Band AI desktop** | ⏳ You | Install, create an agent pointed at this folder, give it one task (e.g. "run pytest and summarise"), record a 20 s clip. |
| Any LLM; Groq recommended, `openai/gpt-oss-120b`; "handle function calling errors" | ✅ Done | `llm.py`: Groq gpt-oss-120b, JSON output instead of function calling, retries, JSON repair. |
| Show **how Hindsight memory is used** | ✅ Done | README "Architecture" + `docs/HACKATHON_PLAYBOOK.md` §5 text to paste. |
| **GitHub repository**, clean and documented | ⏳ You | Code, README, docs, 24 tests ready. You push it (keys stay in `.env`, never committed). |
| **Demo video** | ⏳ You | Script in `docs/DEMO_SCRIPT.md`; add the learning-curve chart (new). |
| **Live project demo to judges** | ✅ Ready | `streamlit run app.py` on your laptop. **No server deployment is required by the brief.** |
| **Article + social post + video per team member** (content guide) | ⏳ You | Drafts in the playbook §4. Check the official content guide for exact challenges. |
| Share project per the **content guide** | ⏳ You | We have not seen the content guide; read it and follow it. |

## "How to make your project stand out"
| Brief says | Status | Proof |
|---|---|---|
| Solve a real business problem (would someone pay $50/month?) | ✅ | CI failure triage and pre-merge risk review; every engineering team pays for CI. |
| Make memory the star; clear before/after | ✅ | Memory on/off toggle and compare mode in the dashboard. |
| Recall context from days or weeks ago | ✅ | Memories carry real dates; recall cites the date of the past incident. |
| Agent builds domain expertise | ✅ | Self-refreshing mental model "Deployment risk playbook". |
| **Show the learning curve** | ✅ New | `scripts/learning_curve.py` + dashboard tab: recognition of repeat failures as memory grows. |
| **Use realistic data, Kaggle or Hugging Face** | ✅ New | 797 real CI failures from Hugging Face (LogChunks, CC-BY-4.0). See `docs/REAL_DATA.md`. |
| Tell a story; value obvious in 60 s | ✅ | Demo script: risky migration → PipelineMind warns with the past outage. |
| Keep scope tight | ✅ | One workflow: CI/CD changes and failures. |
| Avoid student projects | ✅ | Professional DevOps use case. |

## Judging criteria
| Criterion (weight) | Our strongest evidence |
|---|---|
| Innovation (30%) | Lives inside the CI pipeline (PR comments), not a chatbot. Two Hindsight products: memory + decision model ("LLM writes, decision model judges"). |
| Use of Hindsight memory (25%) | All four memory operations, two banks, mental model, and a **measured** learning curve on real data. |
| Technical implementation (20%) | 24 offline tests, never breaks CI, retries, fallbacks, key checks. |
| User experience (15%) | Dashboard with on/off compare; PR comments with 🟢🟠🔴 and cited past incidents. |
| Real-world impact (10%) | 56% of real CI failures in LogChunks repeat an earlier one: the time a memory saves. |

## About "deployment"
The brief never asks you to deploy or host the app. "Deployment" appears in PipelineMind
only as **data** (the agent remembers deployments and their outcomes). The GitHub Actions
workflow is optional; it makes the demo stronger because judges see PipelineMind comment on
a real pull request.
