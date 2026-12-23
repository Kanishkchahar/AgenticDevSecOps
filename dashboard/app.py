"""
app.py — FastAPI backend for the AgenticDevSecOps dashboard.

Run with:
    uvicorn app:app --host 0.0.0.0 --port 8787 --reload

Endpoints:
    GET  /api/status          -> full pipeline status snapshot (runs, jobs, AI PRs, comments)
    GET  /api/runs            -> recent devsecops-pipeline.yml runs
    GET  /api/runs/{run_id}   -> one run's jobs
    GET  /api/ai-activity     -> open AI PRs + recent AI-authored comments
    POST /api/chat            -> {"message": "..."} -> classifies + acts or answers
    POST /api/dispatch        -> direct task dispatch (used by the Quick Actions buttons)
    GET  /                    -> the dashboard UI (static/index.html)
"""
import os
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

try:
    from dotenv import load_dotenv
    load_dotenv()  # loads dashboard/.env if present; no-op if missing
except ImportError:
    pass

from github_client import GitHubClient
import chat_agent

app = FastAPI(title="AgenticDevSecOps Dashboard")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def get_client() -> GitHubClient:
    try:
        return GitHubClient()
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/")
async def root():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


@app.get("/api/runs")
async def get_runs(limit: int = 10):
    client = get_client()
    try:
        runs = await client.list_workflow_runs("devsecops-pipeline.yml", per_page=limit)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"GitHub API error: {e}")
    return {"runs": [_summarize_run(r) for r in runs]}


@app.get("/api/runs/{run_id}")
async def get_run_detail(run_id: int):
    client = get_client()
    try:
        run = await client.get_run(run_id)
        jobs = await client.list_run_jobs(run_id)
        artifacts = await client.list_run_artifacts(run_id)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"GitHub API error: {e}")
    return {
        "run": _summarize_run(run),
        "jobs": [_summarize_job(j) for j in jobs],
        "artifacts": [{"name": a["name"], "id": a["id"], "size_in_bytes": a["size_in_bytes"]} for a in artifacts],
    }


@app.get("/api/ai-activity")
async def get_ai_activity():
    client = get_client()
    try:
        ai_prs = await client.list_ai_prs()
        comments = await client.list_recent_comments()
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"GitHub API error: {e}")
    return {
        "ai_pull_requests": [_summarize_pr(p) for p in ai_prs],
        "recent_comments": [_summarize_comment(c) for c in comments],
    }


@app.get("/api/status")
async def get_status():
    """One-shot snapshot the dashboard polls and the chat uses for grounding."""
    client = get_client()
    try:
        runs = await client.list_workflow_runs("devsecops-pipeline.yml", per_page=5)
        ai_prs = await client.list_ai_prs()
        comments = await client.list_recent_comments(per_page=10)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"GitHub API error: {e}")

    phase_jobs = {}
    if runs:
        try:
            jobs = await client.list_run_jobs(runs[0]["id"])
            phase_jobs = _map_jobs_to_phases(jobs)
        except Exception:
            # Non-fatal — the stat strip just shows "—" for phases we
            # couldn't resolve; the rest of the dashboard still works.
            phase_jobs = {}

    return {
        "repo": client.repo,
        "recent_runs": [_summarize_run(r) for r in runs],
        "latest_run_phase_status": phase_jobs,
        "ai_pull_requests": [_summarize_pr(p) for p in ai_prs],
        "recent_comments": [_summarize_comment(c) for c in comments],
    }


class ChatRequest(BaseModel):
    message: str


@app.post("/api/chat")
async def chat(req: ChatRequest):
    if not req.message or not req.message.strip():
        raise HTTPException(status_code=400, detail="message is required")

    client = get_client()
    classification = chat_agent.classify_message(req.message)

    if classification.get("intent") == "action":
        task = classification.get("task") or "custom"
        try:
            await client.dispatch_ai_task(
                task=task,
                target=classification.get("target") or "apps/sample-go-app",
                image_tag=classification.get("image_tag") or "",
                instruction=classification.get("instruction") or req.message,
            )
        except Exception as e:
            return {
                "intent": "action",
                "task": task,
                "dispatched": False,
                "reply": f"I understood you want `{task}`, but dispatching it to GitHub Actions failed: {e}",
            }
        return {
            "intent": "action",
            "task": task,
            "dispatched": True,
            "reply": (
                f"Done — I dispatched **{task}** on GitHub Actions "
                f"(target: `{classification.get('target') or 'apps/sample-go-app'}`"
                + (f", instruction: \"{classification.get('instruction')}\"" if classification.get("instruction") else "")
                + "). It'll show up in the Recent Runs panel in a few seconds, and when it finishes "
                "it'll open a PR for you to review — I never merge automatically."
            ),
        }

    # Read-only question: ground the answer in live status data.
    try:
        runs = await client.list_workflow_runs("devsecops-pipeline.yml", per_page=5)
        ai_prs = await client.list_ai_prs()
        comments = await client.list_recent_comments(per_page=10)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"GitHub API error: {e}")

    snapshot = {
        "recent_runs": [_summarize_run(r) for r in runs],
        "open_ai_pull_requests": [_summarize_pr(p) for p in ai_prs],
        "recent_comments": [_summarize_comment(c) for c in comments],
    }
    reply = chat_agent.answer_question(req.message, snapshot)
    return {"intent": "question", "reply": reply}


class DispatchRequest(BaseModel):
    task: str
    target: Optional[str] = "apps/sample-go-app"
    image_tag: Optional[str] = ""
    instruction: Optional[str] = ""


@app.post("/api/dispatch")
async def dispatch(req: DispatchRequest):
    if req.task not in chat_agent.TASK_CHOICES:
        raise HTTPException(status_code=400, detail=f"task must be one of {chat_agent.TASK_CHOICES}")
    client = get_client()
    try:
        await client.dispatch_ai_task(
            task=req.task, target=req.target or "", image_tag=req.image_tag or "", instruction=req.instruction or ""
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Dispatch failed: {e}")
    return {"dispatched": True, "task": req.task}


def _map_jobs_to_phases(jobs: list) -> dict:
    """
    Maps the pipeline's real GitHub Actions job names to the dashboard's
    4 phase keys. Job names here must match the `name:` fields in
    .github/workflows/devsecops-pipeline.yml — if that workflow's job names
    change, update this mapping too.
    """
    phase_map = {
        "build_and_scan": "Phase 1: Build & Scan",
        "test": "Phase 2: Test",
        "release": "Phase 3: Release",
        "deploy": ("Phase 4: Deploy — Staging", "Phase 4: Deploy — Production (manual gate)"),
    }
    by_name = {j.get("name"): j for j in jobs}
    result = {}
    for phase_key, names in phase_map.items():
        names = (names,) if isinstance(names, str) else names
        matched = next((by_name[n] for n in names if n in by_name), None)
        result[phase_key] = _summarize_job(matched) if matched else None
    return result


# ---- Summarizers: trim GitHub's verbose payloads to what the UI needs -----

def _summarize_run(r: dict) -> dict:
    return {
        "id": r["id"],
        "name": r.get("display_title") or r.get("name"),
        "status": r.get("status"),
        "conclusion": r.get("conclusion"),
        "event": r.get("event"),
        "branch": r.get("head_branch"),
        "created_at": r.get("created_at"),
        "updated_at": r.get("updated_at"),
        "html_url": r.get("html_url"),
    }


def _summarize_job(j: dict) -> dict:
    return {
        "name": j.get("name"),
        "status": j.get("status"),
        "conclusion": j.get("conclusion"),
        "started_at": j.get("started_at"),
        "completed_at": j.get("completed_at"),
        "html_url": j.get("html_url"),
    }


def _summarize_pr(p: dict) -> dict:
    return {
        "number": p.get("number"),
        "title": p.get("title"),
        "branch": p.get("head", {}).get("ref"),
        "html_url": p.get("html_url"),
        "created_at": p.get("created_at"),
        "user": p.get("user", {}).get("login"),
    }


def _summarize_comment(c: dict) -> dict:
    body = c.get("body", "")
    return {
        "html_url": c.get("html_url"),
        "created_at": c.get("created_at"),
        "user": c.get("user", {}).get("login"),
        "preview": body[:280] + ("..." if len(body) > 280 else ""),
    }
