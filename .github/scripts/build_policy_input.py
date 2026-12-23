#!/usr/bin/env python3
"""Builds the combined JSON input consumed by the OPA release.rego policy,
from the phase-1 and phase-2 findings artifacts."""
import argparse
import json


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase1", required=True)
    ap.add_argument("--phase2", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    with open(args.phase1) as f:
        p1 = json.load(f)
    with open(args.phase2) as f:
        p2 = json.load(f)

    policy_input = {
        "secrets_found": p1.get("secrets_found", 0),
        "critical_vulns": p1.get("critical_vulns", 0),
        "high_vulns": p1.get("high_vulns", 0),
        "sbom_present": p1.get("sbom_present", False),
        "dockerfile_lint_passed": p1.get("dockerfile_lint_passed", True),
        "tests_passed": bool(p2.get("tests_passed")),
    }
    # NOTE: image signing happens in the Deploy phase, after the image is
    # pushed to the registry — it cannot be checked here. The release.rego
    # policy does not gate on it for that reason.

    with open(args.out, "w") as f:
        json.dump(policy_input, f, indent=2)
    print(f"Wrote {args.out}: {policy_input}")


if __name__ == "__main__":
    main()
