# Hackathon playbook: PipelineMind

Every requirement in the problem statement, mapped to what you do and where.

## 1. What the organisers require, and where it's covered
| Requirement (problem statement) | How PipelineMind meets it | Your action |
|---|---|---|
| Build with **Hindsight** | retain, recall, reflect, a mental model, **and the hs-decide-1-flash decision model**, used on every PR | SETUP steps 3–6 |
| **Download and use Band AI desktop** | used to drive the coding agent on this repo | SETUP step 12; show it in the video |
| Real business problem, professional, **not student-centric** | Repeat production incidents (DevOps Pipeline Agent from their own list) | ✅ |
| **Memory is the star** (25%) | On/off comparison; it cites past incidents by ID and date; learns from today's PRs | DEMO "learning moment" |
| Shows **improvement over time** | New CI runs are retained, then cited by the next PR; the playbook updates itself | DEMO "learning moment" |
| **Realistic data** | Fictional "ShopFlow" history with real-sounding incidents, errors and numbers | ✅ `data/demo_history.json` |
| **GitHub repo**, clean and documented | Modules, 15 tests, CI, README, docs | SETUP step 8 |
| **Demo video** | Script in section 3 | record |
| **Live demo** | `docs/DEMO_SCRIPT.md`, 3-minute version | rehearse twice |
| **Article, social post and video** per team member (content guide) | Drafts in section 4 | publish |
| **Explanation of how Hindsight is used** | Section 5 (paste into the form) | submit |

> ⚠️ Not in the problem statement: the **deadline**, the **content guide** details, and the **registration link**. Get them from the event page or the Hindsight Community Slack and follow those exact rules.

## 1b. Why this idea (shortlist scorecard)
Ideas from the organisers' own list, my scores 1–5 against the judging weights:

| Idea | Innovation 30% | Memory 25% | Tech 20% | UX 15% | Impact 10% | Weighted |
|---|---|---|---|---|---|---|
| **DevOps Pipeline Agent (PipelineMind)** | 4 (acts inside CI, not a chat) | 5 (cites past incidents, learns per PR) | 5 (Actions + decision model) | 4 (comments in the PR) | 5 | **4.55** |
| Incident Response Agent | 3 | 5 | 3 | 3 | 5 | 3.70 |
| Code Review Agent | 3 | 4 | 4 | 4 | 4 | 3.70 |
| Customer Support Agent | 2 | 4 | 3 | 4 | 4 | 3.20 |

PipelineMind wins because it runs in a **real, live workflow** (every PR), so "learning over time" is visible, not just claimed.

## 2. Judging criteria, and your proof
| Criterion | Weight | Show this |
|---|---|---|
| Innovation | 30% | Not a chatbot: a memory that acts **inside the pipeline**, on PRs, automatically |
| Use of Hindsight memory | 25% | Off → generic, on → cites DEP-114; new memories appear live; the self-updating playbook |
| Technical implementation | 20% | GitHub Actions integration, decision model + LLM split with fallback, 19 tests, never breaks CI |
| User experience | 15% | Comments where developers already work (the PR); a clear 🟢🟠🔴 rating and checklist |
| Real-world impact | 10% | Every software team has repeat incidents; easy to adopt (one workflow file and two secrets) |

## 3. Demo video (2–3 min). Record with OBS Studio or Windows `Win + Alt + R`
| Time | Screen | Narration |
|---|---|---|
| 0:00–0:15 | Title: "PipelineMind: your CI/CD pipeline's long-term memory" | Hook |
| 0:15–0:35 | A short "incident postmortem" slide | "The same kinds of change keep breaking production. CI has no memory." |
| 0:35–1:05 | Dashboard compare, off vs on | The before/after |
| 1:05–1:35 | GitHub PR #1: HIGH risk comment | "Live in GitHub Actions on every PR" |
| 1:35–2:05 | PR #2: failure + "Seen before ✅" triage | "It recognises failures and the fix that worked" |
| 2:05–2:25 | Hindsight Cloud UI showing new memories + playbook | "It learns from every run" |
| 2:25–2:40 | Band AI desktop driving the coding agent on this repo | "Built with Band" |
| 2:40–2:55 | Architecture diagram + repo link | Close |

## 4. Content drafts (adjust to the official content guide)

### Social post (LinkedIn / X)
> Production incidents repeat because CI/CD has no memory.
> I built **PipelineMind** at the #Hindsight hackathon: an agent that remembers every build, deploy and incident, and comments on your pull request when a change looks like something that broke prod before.
> 🔴 "HIGH risk: same pattern as the 18 Sep outage: CREATE INDEX without CONCURRENTLY locked checkout for 4 minutes."
> It runs live in GitHub Actions, triages failures with fixes that worked before, and writes its own risk playbook.
> Powered by @Vectorize Hindsight memory + Groq.
> 🔗 Repo: (your GitHub link) · 🎥 Demo: (your video link)
> #AIAgents #DevOps #CICD #GitHubActions #Hindsight

### Article (~800 words; dev.to, Medium or LinkedIn)
1. **Hook:** "The migration that took checkout down, twice."
2. **The gap:** CI shows this run's logs; postmortems live in docs nobody reads at PR time.
3. **What PipelineMind does:** PR risk review, failure triage, run memory, risk playbook (with screenshots).
4. **How Hindsight makes it work:**
   - retain with timestamps, tags and metadata;
   - recall before every review;
   - the agent retains its own reviews;
   - reflect for questions;
   - a mental model refreshed after consolidation.
5. **Before/after:** the same PR with memory off and on.
6. **Engineering choices:** never break CI, JSON instead of function calling, tests with an offline memory.
7. **What I learned:** memory needs structure (IDs, dates, outcome, root cause, fix); failures are the most valuable memories.
8. **Next:** Argo CD/Kubernetes events, PagerDuty import, Slack digest. Links.

### Short video (under 60 s, Reels/Shorts)
10 s problem → 25 s PR comment "HIGH risk, same as 18 Sep outage" → 15 s "Seen before ✅" triage → 10 s repo link.

## 5. "How Hindsight memory is used" (paste into the submission)
PipelineMind stores every CI run, deployment, incident and team rule in a Hindsight memory bank using `retain`, with the event date as timestamp, tags (ci, deploy, incident, success, failure, problem, lesson, review, triage) and metadata (event ID, outcome, service). On every pull request, GitHub Actions runs PipelineMind, which calls `recall` with the PR title and changed files to find similar past changes and what they broke. A Groq LLM turns those memories into a LOW/MEDIUM/HIGH risk review that cites specific past incidents, posted as a PR comment. When tests fail, PipelineMind recalls past failures with similar errors and posts a triage with the fix that worked before. Every run's outcome is retained automatically, and the agent also retains its own reviews and triages as experience, so it improves with each PR. `reflect` answers questions across the whole history ("which changes cause our outages?"), and a mental model, *Deployment risk playbook*, with `refresh_after_consolidation`, keeps a self-updating playbook. Following Hindsight's "the LLM writes, the decision model judges" design, the typed judgements (risk level, and which past failure a new failure matches) are made by Hindsight's decision model hs-decide-1-flash through the Inference API, with probabilities shown in the PR comment; Groq only writes the explanation, and takes over the decision if the decision model is unavailable. A memory on/off toggle shows the difference: generic advice without memory, team-specific warnings with it.

## 6. Plan (adjust to the deadline)
| Day | Work |
|---|---|
| 1 | SETUP steps 1–10 (keys, tests, seed, push, secrets, first green CI) |
| 2 | DEMO scenarios 1–3 + learning moment; fix anything that breaks; screenshots |
| 3 | Record the video; write the article and post; Band AI clip |
| 4 | Submit; rehearse the live demo twice; keep the backup video ready |

## 7. Submission checklist
- [ ] Public repo, README with screenshots/GIF, `pytest` green, Actions green
- [ ] **No secrets in the repo** (`.env` not committed; keys only in GitHub Secrets)
- [ ] Demo PRs visible on GitHub with PipelineMind comments
- [ ] Demo video link in the README
- [ ] Article + social post + short video published (every team member)
- [ ] "How Hindsight is used" text submitted
- [ ] Band AI desktop used and shown
- [ ] Live demo rehearsed; backup video ready

## 8. Honesty rules (they protect you in front of judges)
- ✅ Say clearly that the demo history is **fictional**.
- ✅ Show real, live runs; don't pre-write comments. Judges may ask you to open a new PR live.
- ❌ Don't upload your employer's code, logs or keys.
- ✅ Call unbuilt ideas (Argo CD, PagerDuty, Slack) **next steps**, not features.
