#!/usr/bin/env python3
"""
fix_agent.py — AI auto-fix for a failed pipeline phase.

SAFETY RAIL (hard rule, not configurable by AI output):
  - This script NEVER pushes to main and NEVER merges anything.
  - It only ever writes to the working tree checked out on the fix branch
    the workflow created beforehand.
  - A secret-leak finding (Gitleaks) is never "fixed" by this script —
    rotating/revoking a secret and rewriting history is a human action.
    The agent produces an advisory note instead of a patch.

Usage:
    python ai/fix_agent.py --phase build_and_scan --findings findings.json --out fix_summary.json
"""
import argparse
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(__file__))
from provider import ai_complete, ProviderError  # noqa: E402

SECRET_PHASE_MARKERS = ("gitleaks", "secret", "secret_detection")

SYSTEM_PROMPT = """You are an automated DevSecOps code-fix agent operating inside a CI pipeline.
You receive structured findings from security/quality tools and must propose the SMALLEST
possible fix that resolves them.

Hard rules:
1. Output ONLY a valid unified diff (git diff format), nothing else — no prose, no markdown fences.
2. Never touch CI/CD credential files, .github/workflows/*secrets*, or anything that looks like a
   credential store.
3. Never widen permissions, disable a security check, or delete a test to make it pass.
4. If you cannot produce a safe fix, output exactly: NO_SAFE_FIX_AVAILABLE
5. Keep the diff minimal and scoped only to the reported findings.
"""


def build_user_prompt(phase, findings, repo_tree):
    return f"""Phase: {phase}

Findings (JSON):
{json.dumps(findings, indent=2)}

Repository file listing (for path context):
{repo_tree}

Produce a unified diff (as would be produced by `git diff`) that fixes these findings with the
minimal possible change. Paths in the diff must be relative to the repo root."""


def get_repo_tree(max_files=400):
    try:
        out = subprocess.run(
            ["git", "ls-files"], capture_output=True, text=True, check=True
        ).stdout
        files = out.strip().splitlines()[:max_files]
        return "\n".join(files)
    except Exception:
        return "(unable to list repo files)"


def is_secret_finding(phase, findings):
    phase_l = phase.lower()
    if any(m in phase_l for m in SECRET_PHASE_MARKERS):
        return True
    blob = json.dumps(findings).lower()
    return any(m in blob for m in SECRET_PHASE_MARKERS)


def apply_diff(diff_text):
    proc = subprocess.run(
        ["git", "apply", "--whitespace=fix", "-"],
        input=diff_text,
        capture_output=True,
        text=True,
    )
    return proc.returncode == 0, proc.stderr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", required=True)
    ap.add_argument("--findings", required=True, help="Path to JSON findings file")
    ap.add_argument("--out", required=True, help="Path to write the fix summary JSON")
    args = ap.parse_args()

    with open(args.findings, "r") as f:
        findings = json.load(f)

    summary = {
        "phase": args.phase,
        "applied": False,
        "advisory_only": False,
        "diff": "",
        "message": "",
        "ai_provider_error": "",
    }

    if is_secret_finding(args.phase, findings):
        summary["advisory_only"] = True
        summary["message"] = (
            "Gitleaks/secret-detection finding: a leaked secret is fixed by ROTATING/REVOKING "
            "the credential at its provider and rewriting git history — not by an automatic "
            "code patch. No AI fix was attempted. A human must rotate the secret, then re-run "
            "this phase."
        )
        with open(args.out, "w") as f:
            json.dump(summary, f, indent=2)
        print(summary["message"])
        return 0

    repo_tree = get_repo_tree()
    user_prompt = build_user_prompt(args.phase, findings, repo_tree)

    try:
        diff_text = ai_complete(SYSTEM_PROMPT, user_prompt, json_mode=False)
    except ProviderError as e:
        summary["message"] = f"AI fix generation failed: {e}"
        summary["ai_provider_error"] = str(e)
        with open(args.out, "w") as f:
            json.dump(summary, f, indent=2)
        print(summary["message"], file=sys.stderr)
        return 1

    if diff_text.strip() == "NO_SAFE_FIX_AVAILABLE" or not diff_text.strip():
        summary["message"] = "AI determined no safe automated fix is available for this finding set."
        with open(args.out, "w") as f:
            json.dump(summary, f, indent=2)
        print(summary["message"])
        return 0

    ok, err = apply_diff(diff_text)
    summary["diff"] = diff_text
    if ok:
        summary["applied"] = True
        summary["message"] = f"AI fix applied for phase '{args.phase}'. Review the diff before merging."
    else:
        summary["message"] = f"AI produced a diff but it did not apply cleanly: {err}"

    with open(args.out, "w") as f:
        json.dump(summary, f, indent=2)
    print(summary["message"])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
