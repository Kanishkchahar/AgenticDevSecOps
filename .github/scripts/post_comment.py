#!/usr/bin/env python3
"""Posts a human-readable status comment on the triggering PR or Issue, using
the GitHub CLI (`gh`), which is preinstalled on GitHub-hosted runners and
authenticated via GITHUB_TOKEN.

Accepts either:
  --file some.md        -> posted verbatim
  --file task_result.json / fix_summary.json -> rendered as a readable card
    (never dumped as raw JSON — that is unreadable for a human skimming a
    PR/Issue thread)
"""
import argparse
import json
import os
import subprocess


STATUS_EMOJI = {True: "✅", False: "❌", None: "ℹ️"}


def render_task_result(data: dict) -> str:
    """Turn a fix_agent.py / task_agent.py JSON result into a readable card."""
    # fix_agent.py/risk_agent.py key their result by "phase"; task_agent.py by "task".
    task = data.get("task") or data.get("phase") or "task"
    applied = data.get("applied")
    built = data.get("built")
    advisory_only = data.get("advisory_only")
    message = data.get("message", "")
    error = data.get("error") or data.get("ai_provider_error")

    if advisory_only:
        emoji = "⚠️"
        headline = f"**Advisory only — no automatic fix was made** (`{task}`)"
    elif error:
        emoji = "❌"
        headline = f"**AI task failed** (`{task}`)"
    elif applied or built:
        emoji = "✅"
        headline = f"**AI task completed** (`{task}`)"
    elif applied is False or built is False:
        emoji = "❌"
        headline = f"**AI task did not complete** (`{task}`)"
    else:
        emoji = "ℹ️"
        headline = f"**AI task result** (`{task}`)"

    lines = [f"{emoji} {headline}", "", message]

    if data.get("written_path"):
        lines.append(f"\n📄 Wrote `{data['written_path']}`")
    if data.get("image_tag") and task == "build_image":
        lines.append(f"\n🐳 Image tag: `{data['image_tag']}`")
    if error:
        lines.append(f"\n```\n{error}\n```")
    if data.get("diff") and not error:
        diff_preview = data["diff"][:1500]
        suffix = "\n... (truncated, see the PR for the full diff)" if len(data["diff"]) > 1500 else ""
        lines.append(f"\n<details><summary>Show proposed diff</summary>\n\n```diff\n{diff_preview}{suffix}\n```\n</details>")

    lines.append(
        "\n---\n_🤖 This is an automated AI agent result. Nothing has been merged to `main` — "
        "a human must review and merge any proposed change._"
    )
    return "\n".join(lines)


def load_as_markdown(path: str) -> str:
    if path.endswith(".json"):
        with open(path) as f:
            data = json.load(f)
        return render_task_result(data)
    with open(path) as f:
        return f.read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", required=True)
    ap.add_argument("--issue", default="")
    ap.add_argument("--pr-url", default="", help="If set, appended as a direct review link")
    args = ap.parse_args()

    body = load_as_markdown(args.file)
    if args.pr_url:
        body += f"\n\n👉 **[Review the PR here]({args.pr_url})**"

    issue_number = args.issue or os.environ.get("PR_NUMBER") or os.environ.get("GITHUB_ISSUE_NUMBER")
    repo = os.environ.get("GITHUB_REPOSITORY", "")

    if not issue_number:
        ref = os.environ.get("GITHUB_REF", "")
        if "pull/" in ref:
            issue_number = ref.split("pull/")[1].split("/")[0]

    if not issue_number or not repo:
        print("No issue/PR number resolvable — printing body instead of commenting:")
        print(body)
        return 0

    subprocess.run(
        ["gh", "issue", "comment", issue_number, "--repo", repo, "--body", body],
        check=False,
    )
    return 0


if __name__ == "__main__":
    main()
