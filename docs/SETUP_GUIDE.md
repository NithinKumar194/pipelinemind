# Setup guide (Windows), step by step

Do the steps in order. Each step says **what you type**, **what you should see**, and **why**.
Commands go in **Anaconda Prompt** or **PowerShell**, unless the step says otherwise.

> ⚠️ Anything written like `YOUR-GITHUB-USERNAME` is a **placeholder**. Replace the whole thing, capitals included, with your real value. Never type it literally.

---

## Step 0: What you need
| Thing | Check | Get it |
|---|---|---|
| Python 3.10 or newer | `python --version` | Miniconda (you have it) |
| Git | `git --version` | git-scm.com/download/win |
| GitHub account | can log in at github.com | github.com |
| Hindsight API key | starts with `hsk_` or similar | ui.hindsight.vectorize.io → API keys |
| Groq API key | starts with `gsk_` | console.groq.com → API Keys |
| Band AI desktop | installed | band.ai |
| VS Code (recommended) | opens | code.visualstudio.com |

## Step 1: Put the project in place
1. Unzip `pipelinemind.zip` to `D:\projects\` (create the folder if needed).
2. You now have `D:\projects\pipelinemind\` containing `README.md`, `app.py` and so on.
```powershell
cd D:\projects\pipelinemind
dir
```
**Why:** one folder holds the whole project. This folder becomes your GitHub repo.

## Step 2: Create a clean Python environment
```powershell
conda create -n pipelinemind python=3.11 -y
conda activate pipelinemind
pip install -r requirements.txt
```
**You should see:** `Successfully installed ... hindsight-client ... streamlit ...`
**Why:** a separate environment keeps this project's packages from breaking your robot or other projects.
Every time you open a new terminal, run `conda activate pipelinemind` first.

## Step 3: Put your keys in `.env` (connects Hindsight and Groq)
```powershell
copy .env.example .env
notepad .env
```
Fill in these two lines (no spaces, no quotes):
```
HINDSIGHT_API_KEY=paste-your-hindsight-key-here
GROQ_API_KEY=paste-your-groq-key-here
```
Save and close.
**Why:** the code reads keys from `.env`, so they never appear in the code.
**Safety:** `.env` is listed in `.gitignore`, so it is **never uploaded** to GitHub. Never paste keys into code, chat or screenshots.

## Step 4: Test the Hindsight connection
```powershell
python scripts\smoke_test_hindsight.py
```
**You should see:**
```
1) Hindsight memory (retain -> recall -> reflect)
   retain OK; waiting 10 s for fact extraction...
   recall OK: 1 memories
     - ... CREATE INDEX without CONCURRENTLY locked the orders table ...
   reflect: ...
2) Hindsight decision model (hs-decide-1-flash)
   OK in 0.4 s: HIGH {'LOW': 0.03, 'MEDIUM': 0.2, 'HIGH': 0.77}
3) Groq LLM
    OK
All checks done.
```
**Why:** this proves every connection works before you build on it: memory (store, search, reason), the decision model (judges risk), and Groq (writes text).
If step 2 says NOT AVAILABLE, the app still works (the LLM decides instead), but tell the Hindsight Slack: your key may need Inference access.
If it fails, check the **Troubleshooting** table at the end.

## Step 5: Run the tests
```powershell
pytest
```
**You should see:** `19 passed`.
**Why:** judges look at code quality. Tests show the project is engineered, not hacked together.

## Step 6: Load the demo history into Hindsight
```powershell
python -m pipelinemind.cli seed
```
**You should see:** `[1/19] retained incident DEP-101` … `Done: 19 memories`.
Then **wait 1–2 minutes**: Hindsight extracts facts and builds connections in the background.
**Check it worked:** open ui.hindsight.vectorize.io → bank `pipelinemind-shopflow` → you should see memories about migrations, pricing, Friday deploys and so on.

## Step 7: Try the dashboard
```powershell
streamlit run app.py
```
Your browser opens `http://localhost:8501`. Try it in this order:
1. **PR risk review** tab → **Compare: without vs with memory**. Without memory: generic. With memory: 🔴 HIGH, citing DEP-114.
2. **Failure triage** → **Triage**. It should say "Seen before ✅" and point to CI-251.
3. **Ask** → the default question. It answers from the whole history.
4. **Risk playbook** → **Show playbook**. The first time it says "being built"; click again after a minute.

Stop the dashboard with `Ctrl + C` in the terminal.

## Step 8: Create the GitHub repository and push
**8.1 Tell Git who you are (once per computer):**
```powershell
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
```
Use your real name and the email of your GitHub account.

**8.2 Create an empty repo on GitHub (website):**
github.com → **+** (top right) → **New repository** → name `pipelinemind` → **Public** → **do not** tick "Add a README" → **Create repository**.

**8.3 Upload the code (in the project folder):**
```powershell
cd D:\projects\pipelinemind
git init
git add .
git status
```
In the `git status` list, check that **`.env` does NOT appear**. If it does, stop and tell me.
```powershell
git commit -m "PipelineMind: CI/CD memory agent with Hindsight"
git branch -M main
git remote add origin https://github.com/YOUR-GITHUB-USERNAME/pipelinemind.git
git push -u origin main
```
In the `remote add` line, replace `YOUR-GITHUB-USERNAME` with your real GitHub username. A browser window may ask you to log in to GitHub: approve it.
**You should see:** `Branch 'main' set up to track remote branch 'main'`. Refresh the GitHub page: your files are there.

## Step 9: Give GitHub Actions the keys (secrets)
On GitHub, open your repo → **Settings** → **Secrets and variables** → **Actions** → **New repository secret**. Add two secrets:

| Name | Value |
|---|---|
| `HINDSIGHT_API_KEY` | your Hindsight key |
| `GROQ_API_KEY` | your Groq key |

**Why:** CI runs on GitHub's computers and needs the keys too. Secrets are encrypted and hidden in logs.

Then check: **Settings → Actions → General → Workflow permissions** → choose **Read and write permissions** → **Save**. This lets PipelineMind comment on PRs.

## Step 10: Watch the first CI run
Repo → **Actions** tab → "CI with PipelineMind memory" → the run from your push should turn **green ✅**.
Open the run → step **PipelineMind remembers this run** → you should see `Retained CI outcome 'success' ...`.
**Why:** from now on, every push and PR is remembered automatically. That's the "real-time" part.

## Step 11: Run the live demo PRs
Follow **docs/DEMO_SCRIPT.md** (3 pull requests, about 15 minutes).

## Step 12: Use Band AI desktop (required by the hackathon)
1. Open Band AI desktop and sign in.
2. Add `D:\projects\pipelinemind` as your project/workspace.
3. Connect the coding agent you use (Claude Code, Cursor or similar), following Band's own on-screen setup.
4. Use it for real tasks on this project, for example "run the tests", "create the demo branch for scenario 2", "explain the CI failure".
5. **Record 10–15 seconds** of this for your demo video and take a screenshot for the article.

Band's exact buttons depend on its version. If the hackathon expects a specific use of Band, ask in the **Hindsight Community Slack** and follow their answer.

## Troubleshooting
| Problem | Cause | Fix |
|---|---|---|
| `Missing in .env or CI secrets: GROQ_API_KEY` | key not set | Step 3 (local) or Step 9 (GitHub) |
| `401` / `Unauthorized` from Hindsight | wrong or expired key | create a new key in Hindsight Cloud |
| `recall OK: 0 memories` | Hindsight still processing | wait 30 s and run again |
| Groq `429 rate limit` | free-tier limit | wait a minute; the code retries automatically |
| No PR comment appears | permissions | Step 9 → Workflow permissions → Read and write |
| `git push` asks for a password | GitHub needs a browser login or token | approve the browser login popup |
| `.env` shows in `git status` | file not ignored | do not commit; check the `.gitignore` file exists in the folder |
| `conda` not recognised | wrong terminal | use **Anaconda Prompt** |
