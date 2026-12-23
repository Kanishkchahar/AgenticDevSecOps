"""
github_client.py — thin async wrapper around the GitHub REST API for the
dashboard backend. Read operations (list runs, jobs, comments, artifacts)
and the one write operation the dashboard needs: dispatching the
"AI On-Demand Task" workflow (the same workflow your /ai comment commands
trigger — the dashboard chat is just another front door to it, not a
second parallel system).
"""
import os
from typing import Any, Optional

import httpx

GITHUB_API = "https://api.github.com"


class GitHubClient:
    def __init__(self, token: Optional[str] = None, repo: Optional[str] = None):
        self.token = token or os.environ.get("GITHUB_TOKEN", "")
        self.repo = repo or os.environ.get("GITHUB_REPO", "")  # "owner/name"
        if not self.token:
            raise RuntimeError("GITHUB_TOKEN is not set. See dashboard/.env.example.")
        if not self.repo:
            raise RuntimeError("GITHUB_REPO is not set (expected 'owner/repo').")

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    async def _get(self, path: str, params: Optional[dict] = None) -> Any:
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.get(f"{GITHUB_API}{path}", headers=self._headers(), params=params)
            resp.raise_for_status()
            return resp.json()

    async def _post(self, path: str, json_body: Optional[dict] = None) -> httpx.Response:
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.post(f"{GITHUB_API}{path}", headers=self._headers(), json=json_body)
            resp.raise_for_status()
            return resp

    # ---- Reads ---------------------------------------------------------

    async def list_workflow_runs(self, workflow_file: str, per_page: int = 10) -> list:
        data = await self._get(
            f"/repos/{self.repo}/actions/workflows/{workflow_file}/runs",
            params={"per_page": per_page},
        )
        return data.get("workflow_runs", [])

    async def get_run(self, run_id: int) -> dict:
        return await self._get(f"/repos/{self.repo}/actions/runs/{run_id}")

    async def list_run_jobs(self, run_id: int) -> list:
        data = await self._get(f"/repos/{self.repo}/actions/runs/{run_id}/jobs")
        return data.get("jobs", [])

    async def list_run_artifacts(self, run_id: int) -> list:
        data = await self._get(f"/repos/{self.repo}/actions/runs/{run_id}/artifacts")
        return data.get("artifacts", [])

    async def list_open_prs(self, per_page: int = 20) -> list:
        return await self._get(f"/repos/{self.repo}/pulls", params={"state": "open", "per_page": per_page})

    async def list_ai_prs(self, per_page: int = 20) -> list:
        """PRs opened on ai-fix/* or ai-task/* branches — the ones a human still needs to review."""
        prs = await self.list_open_prs(per_page=per_page)
        return [p for p in prs if p.get("head", {}).get("ref", "").startswith(("ai-fix/", "ai-task/"))]

    async def list_recent_comments(self, per_page: int = 15) -> list:
        """Recent issue/PR comments repo-wide — surfaces AI risk summaries and task results."""
        return await self._get(
            f"/repos/{self.repo}/issues/comments",
            params={"per_page": per_page, "sort": "created", "direction": "desc"},
        )

    # ---- Writes ----------------------------------------------------------

    async def dispatch_ai_task(self, task: str, target: str = "", image_tag: str = "", instruction: str = "", ref: str = "main") -> None:
        """
        Triggers the SAME 'AI On-Demand Task' workflow the /ai comment
        commands use (.github/workflows/ai-on-demand-task.yml). The dashboard
        chat is a second front door onto one system, not a parallel one.
        """
        inputs = {"task": task}
        if target:
            inputs["target"] = target
        if image_tag:
            inputs["image_tag"] = image_tag
        if instruction:
            inputs["instruction"] = instruction

        await self._post(
            f"/repos/{self.repo}/actions/workflows/ai-on-demand-task.yml/dispatches",
            json_body={"ref": ref, "inputs": inputs},
        )

    async def dispatch_pipeline(self, run_deploy: bool = False, ref: str = "main") -> None:
        await self._post(
            f"/repos/{self.repo}/actions/workflows/devsecops-pipeline.yml/dispatches",
            json_body={"ref": ref, "inputs": {"run_deploy": str(run_deploy).lower()}},
        )
