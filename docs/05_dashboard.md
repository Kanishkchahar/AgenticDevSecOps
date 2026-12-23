# The Control Dashboard

## The problem it solves

The raw GitHub Actions tab is functional but not a great at-a-glance view
of pipeline health, and there's no way to just "ask" the pipeline something
without writing a PR comment or editing YAML directly.

## What it is

A self-hosted web app (`dashboard/`) you run alongside the repo:
- A **FastAPI backend** (`dashboard/app.py`) that reads live data from
  GitHub's REST API and exposes a small set of endpoints
- A **plain HTML/CSS/JS frontend** (`dashboard/static/`) — no framework,
  no build step

## What it shows

- **Phase health strip** — ✅/❌/⏳ for each of the 4 pipeline phases, read
  from the *actual* job status of the latest run (not guessed from the
  overall run conclusion)
- **Recent Pipeline Runs** — polls every 8 seconds
- **AI Pull Requests Awaiting Review** — every open PR on an `ai-fix/*` or
  `ai-task/*` branch, so nothing the AI proposed gets forgotten
- **Recent AI Activity** — risk summaries and task results posted as
  comments
- **Quick Actions** — one-click buttons for the 3 on-demand task types
- **Chat** — ask a question (read-only, grounded in live data) or tell it
  to do something

## Why these specific tools

**FastAPI** because the dashboard only needs a thin read/dispatch layer
over GitHub's REST API — no database, no heavy framework needed for that.

**Plain JS/CSS, no framework** because the UI is simple enough (a few
panels, a chat box) that adding a build pipeline would cost more in
maintenance than it would save in developer convenience.

## Why the chat doesn't run a second AI system

`dashboard/chat_agent.py` classifies your message as either an action or a
question, then:
- For an **action** ("write a Dockerfile"), it dispatches the exact same
  `ai-on-demand-task.yml` workflow the PR-comment path uses — same
  `ai/task_agent.py`, same safety rail, same branch+PR behavior.
- For a **question** ("is release green?"), it answers read-only, grounded
  in live GitHub data — it cannot invent a run status that doesn't exist.

This keeps the dashboard a **front door**, not a parallel brain with its
own rules to keep in sync with the rest of the pipeline.

## Starting it

From the repo root:
```bash
./run.sh
```
This checks prerequisites, bootstraps `dashboard/.env` from the example
template on first run (and stops so you can fill in your GitHub
token/repo/AI keys), sets up the Python virtual environment, and starts the
dashboard at `http://localhost:8787`.

## A known limitation

The dashboard's chat and dispatch endpoints have **no authentication** —
anyone who can reach the port can trigger real GitHub Actions runs. This is
an accepted trade-off for local-only use; if you ever expose the dashboard
beyond your own machine, add auth before doing so.
