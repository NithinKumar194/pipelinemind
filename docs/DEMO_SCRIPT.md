# Demo script: three live pull requests

Do this **after** SETUP_GUIDE steps 1–10, so the demo history is seeded and the repo is on GitHub with secrets.
Run the commands in the project folder (`D:\projects\pipelinemind`) with `conda activate pipelinemind`.

| # | Pull request | What PipelineMind should do | Proves |
|---|---|---|---|
| 1 | Risky DB migration | 🔴 HIGH risk, cites the 18 Sep index outage (DEP-114) | It **remembers** incidents |
| 2 | Pricing "speed-up" bug | Warns before tests, then failure triage "Seen before ✅" with the past fix | It **recalls fixes** |
| 3 | Harmless docs change | 🟢 LOW risk | It is **not** a nag |
| + | Re-open a pricing PR | Cites PR #2's failure | It **learns** in real time |

---

## Scenario 1: risky migration (about 3 min)
```powershell
git checkout main
git pull
git checkout -b demo/index-orders-customer
Set-Content migrations\0007_index_orders_customer.sql "CREATE INDEX idx_orders_customer ON orders (customer_id);"
git add migrations\0007_index_orders_customer.sql
git commit -m "Speed up order history: index orders.customer_id"
git push -u origin demo/index-orders-customer
```
On GitHub a yellow bar appears: **Compare & pull request** → **Create pull request**.
Wait about 1 minute (Actions tab). **Expected PR comment:**
> 🔴 PipelineMind risk review: **HIGH**. Plain CREATE INDEX on the large orders table… same as DEP-114 (18 Sep, 4 min of failed checkouts)… Before merging: use CREATE INDEX CONCURRENTLY in its own migration…

Tests are green: the code is fine, but **the deploy would be dangerous**. Only memory can know that.
Under the title, note the line **"⚖️ Risk decided by Hindsight decision model hs-decide-1-flash: HIGH 8x%"**. Point it out to judges: the decision model judges, the LLM writes.

## Scenario 2: pricing bug, warning then triage (about 4 min)
```powershell
git checkout main
git checkout -b demo/float-pricing
code sample_service\pricing.py
```
In VS Code, change this line inside `to_money`:
```python
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)
```
to:
```python
    return Decimal(str(round(float(value), 2)))  # faster float rounding
```
Save, then:
```powershell
git add sample_service\pricing.py
git commit -m "Faster price rounding using float"
git push -u origin demo/float-pricing
```
Open the PR. **Expected:**
1. A **risk review** warning that float money maths broke pricing before (CI-251, 10 Oct) and the team rule "money is always Decimal".
2. Tests **fail** (`test_half_cent_rounds_up`), and a second comment appears: 🛠️ **failure triage: Seen before ✅**, cause float rounding, fix Decimal with ROUND_HALF_UP.

Then fix it, so the team sees the full loop. This takes the correct file back from `main` and commits it:
```powershell
git checkout main -- sample_service\pricing.py
git commit -m "Revert to Decimal rounding (per PipelineMind triage)"
git push
```
CI turns green ✅, and PipelineMind remembers both the failure **and** the recovery.

## Scenario 3: harmless change (about 1 min)
```powershell
git checkout main
git checkout -b demo/docs-typo
Add-Content README.md "`n_Demo: docs-only change._"
git add README.md
git commit -m "Docs: small README note"
git push -u origin demo/docs-typo
```
Open the PR. **Expected:** 🟢 **LOW**. A good assistant doesn't cry wolf.

## The learning moment (about 2 min)
1. Open **ui.hindsight.vectorize.io** → bank `pipelinemind-shopflow` → show the **new memories** from today's PRs: CI runs, reviews, the triage.
2. Make one more small pricing PR (any edit to `sample_service/pricing.py`). The risk review now also cites **today's failed CI run from PR #2**, which it learned 10 minutes ago.
3. Dashboard (`streamlit run app.py`) → **Risk playbook**: the self-updating playbook now includes the pricing lesson.

## Memory on vs off (about 1 min, dashboard)
**PR risk review** tab → **Compare: without vs with memory** with the index migration example.
Left: generic "add an index, looks fine". Right: 🔴 HIGH with DEP-114. **That difference is the whole product.**

---

## 3-minute version for judges (live)
| Time | Do | Say |
|---|---|---|
| 0:00 | Title slide or README | "Production incidents repeat because CI has no memory. PipelineMind gives it one." |
| 0:20 | Dashboard compare, off vs on | "Same agent, same PR. Without memory: fine. With Hindsight: this is the outage from 18 September." |
| 1:00 | GitHub PR #1 comment | "This runs live on every pull request in GitHub Actions." |
| 1:30 | PR #2: failing test + triage comment | "When tests fail, it recognises the failure and gives the fix that worked last time." |
| 2:10 | Hindsight UI: new memories | "Every run is remembered. It's learning right now." |
| 2:35 | Risk playbook | "And it writes the team's playbook by itself." |
| 2:50 | Close | "Fewer repeat incidents. Next: Argo CD, PagerDuty, Slack." |

**Backup:** record this whole demo as a video the day before. If Wi-Fi or an API fails live, play the video.

## Reset between rehearsals
Close the demo PRs on GitHub (don't merge), then delete the branches:
```powershell
git checkout main
git branch -D demo/index-orders-customer demo/float-pricing demo/docs-typo
git push origin --delete demo/index-orders-customer demo/float-pricing demo/docs-typo
```
Memories stay in Hindsight. That's fine: the agent simply knows more.
