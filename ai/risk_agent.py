#!/usr/bin/env python3
"""
risk_agent.py — Advisory-only AI risk summary for the Release phase.

This agent NEVER proposes code changes and NEVER approves/denies a gate.
It reads the aggregated scan + test + OPA results for the build and
produces a human-readable risk summary that is posted as a PR/commit
comment and as a job artifact, to help the human reviewer decide whether
to pass the manual release gate.

Usage:
    python ai/risk_agent.py --report report.json --out risk_summary.md
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from provider import ai_complete, ProviderError  # noqa: E402

SYSTEM_PROMPT = """You are an advisory DevSecOps release-risk analyst. You NEVER approve or deny a
release, and you NEVER propose code changes — you only summarize risk for a human approver who
makes the final call at a manual gate.

Write a concise markdown risk summary with these sections:
## Overall Risk: <Low|Medium|High|Critical>
## Key Findings
(bulleted, worst first)
## Unresolved Items
(what is still open and why it matters)
## Recommendation
(one paragraph, clearly advisory — e.g. "Recommend holding release until X is addressed" — but
make clear the human approver decides)

Be specific and reference actual finding counts/severities from the input. Do not invent data not
present in the input."""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", required=True, help="Aggregated JSON report for the build")
    ap.add_argument("--out", required=True, help="Path to write the markdown risk summary")
    args = ap.parse_args()

    with open(args.report, "r") as f:
        report = json.load(f)

    user_prompt = f"Aggregated pipeline report (JSON):\n{json.dumps(report, indent=2)}"

    try:
        summary_md = ai_complete(SYSTEM_PROMPT, user_prompt, json_mode=False)
    except ProviderError as e:
        summary_md = (
            "## Overall Risk: Unknown\n\n"
            f"AI risk analysis could not run: {e}\n\n"
            "A human reviewer must assess this build manually before approving the release gate."
        )

    header = (
        "_This is an AI-generated advisory summary. It does not approve or block this release — "
        "a human must review and action the manual release gate._\n\n"
    )
    with open(args.out, "w") as f:
        f.write(header + summary_md + "\n")

    print(f"Risk summary written to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
