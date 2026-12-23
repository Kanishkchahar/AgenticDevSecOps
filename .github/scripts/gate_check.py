#!/usr/bin/env python3
"""
Prepares the OPA policy input for a phase and, for the `test` phase (which
has no corresponding OPA rule — Phase 1 and Phase 3 share the OPA-based
release policy, Phase 2's own checks are purely mechanical pass/fail), also
evaluates that phase's gate directly in Python.

For `build_and_scan`: writes --out as the JSON input OPA evaluates against
`data.policies.release.allow_phase1` in policies/release.rego — this script
no longer duplicates the threshold numbers itself. See that file for the
single source of truth on every number (secrets, vuln counts, SBOM, lint).

For `test`: still gates directly in Python — go test / header probe
pass/fail isn't a "release readiness" concern that belongs in the shared
OPA release policy, so no duplication risk exists here to fix.
"""
import argparse
import json
import sys


def build_opa_input_phase1(f: dict) -> dict:
    """Maps phase-1 findings to the exact field names release.rego expects."""
    return {
        "secrets_found": f.get("secrets_found", 0),
        "critical_vulns": f.get("critical_vulns", 0),
        "high_vulns": f.get("high_vulns", 0),
        "sbom_present": f.get("sbom_present", False),
        "dockerfile_lint_passed": f.get("dockerfile_lint_passed", True),
    }


def gate_test(f: dict) -> list:
    reasons = []
    if f.get("tests_passed") is False:
        reasons.append(f"Go tests failed: {f.get('failed_tests')}")
    if f.get("header_probe_passed") is False:
        reasons.append(f"Missing security headers: {f.get('missing_headers')}")
    return reasons


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--findings", required=True)
    ap.add_argument("--phase", required=True, choices=["build_and_scan", "test"])
    ap.add_argument(
        "--out",
        default="",
        help="For build_and_scan: path to write the OPA policy input JSON. "
        "Ignored for test (that phase gates directly, no OPA call).",
    )
    args = ap.parse_args()

    with open(args.findings) as fh:
        findings = json.load(fh)

    if args.phase == "build_and_scan":
        if not args.out:
            print("::error::--out is required for --phase build_and_scan", file=sys.stderr)
            sys.exit(2)
        opa_input = build_opa_input_phase1(findings)
        with open(args.out, "w") as fh:
            json.dump(opa_input, fh, indent=2)
        print(f"Wrote OPA policy input to {args.out}: {opa_input}")
        print("Gate decision is made by the next step (OPA eval against policies/release.rego).")
        return

    # test phase: gate directly, same as before
    reasons = gate_test(findings)
    if reasons:
        print("::error::Phase 'test' gate FAILED:")
        for r in reasons:
            print(f"  - {r}")
        sys.exit(1)
    print("Phase 'test' gate passed.")


if __name__ == "__main__":
    main()
