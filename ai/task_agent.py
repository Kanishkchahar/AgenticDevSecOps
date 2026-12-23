#!/usr/bin/env python3
"""
task_agent.py — executes an on-demand AI task requested by a human, either via
a `/ai <task>` PR/Issue comment command or a manual workflow_dispatch input.

Supported tasks:
  - write_dockerfile      : AI writes/updates apps/<target>/Dockerfile
  - build_image           : docker build (+ optional push, handled by the caller workflow)
  - custom                : free-form instruction, AI decides which files to add/modify
                             (returns a unified diff, same safety rail as fix_agent.py)

This script NEVER pushes to main or merges. The calling workflow is
responsible for committing output to a dedicated branch and opening a PR —
the human always merges.

Usage:
    python ai/task_agent.py --task write_dockerfile --target apps/sample-go-app --out result.json
    python ai/task_agent.py --task custom --instruction "add a healthcheck to the Dockerfile" --out result.json
"""
import argparse
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(__file__))
from provider import ai_complete, ProviderError  # noqa: E402

DOCKERFILE_SYSTEM_PROMPT = """You are a DevSecOps AI agent that writes production-grade, SECURE
Dockerfiles for Go services. Apply these rules unless the target app clearly requires otherwise:
- Multi-stage build (builder stage with the Go toolchain, minimal final stage).
- Final stage uses a minimal/distroless or alpine base, pinned by digest or specific tag (never
  `latest`).
- Run as a non-root user in the final image.
- No secrets, API keys, or credentials baked into any layer.
- Only copy the compiled binary (and strictly required static assets) into the final stage.
- Expose only the port(s) the service actually listens on.
- Add a HEALTHCHECK instruction when practical, using the probe binary's own exit code (do not
  append shell operators like `|| exit 1` to an exec-form CMD array — that is invalid syntax).
- Set GOFLAGS/CGO_ENABLED appropriately for a static binary when feasible.

Output ONLY the raw Dockerfile content. No markdown fences, no commentary."""

CUSTOM_SYSTEM_PROMPT = """You are an automated DevSecOps engineering agent operating inside a CI
pipeline, executing a task a human requested through a chat command.

Hard rules:
1. Output ONLY a valid unified diff (git diff format) — no prose, no markdown fences.
2. Never touch credentials, secrets files, or CI/CD auth configuration.
3. Never weaken a security control to satisfy the request.
4. If the instruction is unsafe or you cannot do it safely, output exactly: NO_SAFE_FIX_AVAILABLE
5. Keep the diff scoped to what was asked."""


def get_repo_tree(max_files=400):
    try:
        out = subprocess.run(["git", "ls-files"], capture_output=True, text=True, check=True).stdout
        return "\n".join(out.strip().splitlines()[:max_files])
    except Exception:
        return "(unable to list repo files)"


def task_write_dockerfile(target, out_path):
    tree = get_repo_tree()
    user_prompt = (
        f"Write a Dockerfile for the Go application located at: {target}\n\n"
        f"Repository file listing (for context):\n{tree}\n\n"
        "If a go.mod exists under that path, use its module name/Go version if visible in the "
        "listing; otherwise use sensible defaults (Go 1.22+)."
    )
    content = ai_complete(DOCKERFILE_SYSTEM_PROMPT, user_prompt, json_mode=False)
    dockerfile_path = os.path.join(target, "Dockerfile")
    os.makedirs(target, exist_ok=True)
    with open(dockerfile_path, "w") as f:
        f.write(content.strip() + "\n")
    return {
        "task": "write_dockerfile",
        "written_path": dockerfile_path,
        "applied": True,
        "message": f"AI wrote {dockerfile_path}. Review before merging.",
    }


def task_build_image(target, image_tag):
    dockerfile_path = os.path.join(target, "Dockerfile")
    if not os.path.exists(dockerfile_path):
        return {
            "task": "build_image",
            "built": False,
            "message": f"No Dockerfile found at {dockerfile_path}. Run write_dockerfile first.",
        }
    proc = subprocess.run(
        ["docker", "build", "-t", image_tag, "-f", dockerfile_path, target],
        capture_output=True,
        text=True,
    )
    return {
        "task": "build_image",
        "built": proc.returncode == 0,
        "image_tag": image_tag,
        "stdout": proc.stdout[-4000:],
        "stderr": proc.stderr[-4000:],
        "message": (
            f"Image '{image_tag}' built successfully."
            if proc.returncode == 0
            else f"docker build failed with exit code {proc.returncode}."
        ),
    }


def task_custom(instruction):
    tree = get_repo_tree()
    user_prompt = f"Task requested by a human reviewer:\n{instruction}\n\nRepository files:\n{tree}"
    diff_text = ai_complete(CUSTOM_SYSTEM_PROMPT, user_prompt, json_mode=False)
    if diff_text.strip() == "NO_SAFE_FIX_AVAILABLE" or not diff_text.strip():
        return {"task": "custom", "applied": False, "message": "AI determined this could not be done safely."}
    proc = subprocess.run(["git", "apply", "--whitespace=fix", "-"], input=diff_text, capture_output=True, text=True)
    ok = proc.returncode == 0
    return {
        "task": "custom",
        "applied": ok,
        "diff": diff_text,
        "message": "AI change applied. Review before merging." if ok else f"Diff failed to apply: {proc.stderr}",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True, choices=[
        "write_dockerfile", "build_image", "custom",
    ])
    ap.add_argument("--target", default="apps/sample-go-app")
    ap.add_argument("--image_tag", default="agentic-devsecops/sample-go-app:task")
    ap.add_argument("--instruction", default="")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    try:
        if args.task == "write_dockerfile":
            result = task_write_dockerfile(args.target, args.out)
        elif args.task == "build_image":
            result = task_build_image(args.target, args.image_tag)
        elif args.task == "custom":
            if not args.instruction:
                raise ValueError("--instruction is required for task=custom")
            result = task_custom(args.instruction)
        else:
            raise ValueError(f"Unknown task {args.task}")
    except ProviderError as e:
        result = {"task": args.task, "error": str(e), "message": f"AI task failed: {e}"}
    except Exception as e:
        result = {"task": args.task, "error": str(e), "message": f"Task failed: {e}"}

    with open(args.out, "w") as f:
        json.dump(result, f, indent=2)
    print(result.get("message", "Done."))
    return 0 if "error" not in result else 1


if __name__ == "__main__":
    sys.exit(main())
