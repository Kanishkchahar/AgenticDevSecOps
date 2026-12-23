# Pipeline Control Dashboard

A self-hosted web dashboard for `AgenticDevSecOps`: live GitHub Actions run
status, AI fix/risk/task activity, and a chat panel to talk to the AI
directly — ask it questions about pipeline state, or tell it to do things
("write a Dockerfile", "build the image", "add logging to main.go").

The chat doesn't run a second AI system — every action it takes dispatches
the **same** `ai-on-demand-task.yml` workflow your `/ai` PR/Issue comments
already use. One system, two front doors.

## What it shows

- **Phase health strip** — real per-job status (✅/❌/⏳) for each of the 4
  pipeline phases, read from the latest run's actual jobs
- **Recent Pipeline Runs** — polling every 8 seconds
- **AI Pull Requests Awaiting Review** — every open PR on an `ai-fix/*` or
  `ai-task/*` branch, so you always know what the AI is waiting on you for
- **Recent AI Activity** — risk summaries and task results posted to PRs/Issues
- **Chat** — ask questions (read-only, grounded in live data) or dispatch
  tasks (same vocabulary as `/ai write_dockerfile`, `/ai build_image`,
  `/ai custom ...`)
- **Quick Actions** — one-click buttons for the three task types

## Setup

**Recommended — from the repo root:**
```bash
./run.sh
```
This handles everything below automatically (env file bootstrap, virtual
environment, dependency install) and tells you exactly what's missing if
something isn't configured yet.

**Manual / from this folder:**
```bash
cp .env.example .env
# edit .env: set GITHUB_TOKEN, GITHUB_REPO, and at least one AI provider key
./run.sh
```

Open http://localhost:8787

### GitHub token scopes

Create a token at **github.com/settings/tokens** with:
- `repo` (read/write — issues, PRs, contents)
- `actions` (read/write — list runs/jobs/artifacts, dispatch workflows)

A fine-grained token scoped to just this repository works too, with
**Actions: Read and write**, **Contents: Read and write**, **Issues: Read
and write**, **Pull requests: Read and write**.

### Why `workflow_dispatch` only works on `main`/a real branch

GitHub only lets you dispatch a workflow that already exists on the target
branch (default `main`). Make sure you've pushed the pipeline files
(including `.github/workflows/ai-on-demand-task.yml`) to the repo before
using the dashboard's chat or Quick Actions.

## Architecture

```
dashboard/
  app.py              FastAPI backend — REST API + serves the frontend
  github_client.py    Thin async GitHub REST API wrapper (reads + workflow_dispatch)
  chat_agent.py        Classifies chat messages into action/question, reuses ai/provider.py
  static/
    index.html         Dashboard layout
    style.css          Dark dashboard theme
    app.js              Polling + chat UI logic
  requirements.txt
  .env.example
  run.sh               One-command local start
```

No separate database — the dashboard is a live view over GitHub's own API,
so it can never drift out of sync with what actually happened in Actions.

## A known limitation

The dashboard's chat and dispatch endpoints have **no authentication** —
anyone who can reach the port can trigger real GitHub Actions runs. This is
an accepted trade-off for local-only use; if you ever expose the dashboard
beyond your own machine, add auth before doing so.
