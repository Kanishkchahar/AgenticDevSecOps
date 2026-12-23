#!/usr/bin/env python3
"""Aggregates raw tool output from one pipeline phase into a single structured
findings JSON that the AI fix/risk agents and the OPA policy gate consume."""
import argparse
import json
import os


def safe_read_json(path):
    if not path or not os.path.exists(path):
        return None
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return None


def safe_read_text(path):
    if not path or not os.path.exists(path):
        return ""
    with open(path) as f:
        return f.read()


def count_trivy_severities(trivy_json):
    counts = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0}
    if not trivy_json:
        return counts
    for result in trivy_json.get("Results", []) or []:
        for vuln in result.get("Vulnerabilities", []) or []:
            sev = vuln.get("Severity", "").upper()
            if sev in counts:
                counts[sev] += 1
    return counts


def parse_go_test_json(path):
    if not path or not os.path.exists(path):
        return {"passed": None, "failed_tests": []}
    failed = []
    passed = True
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                evt = json.loads(line)
            except Exception:
                continue
            if evt.get("Action") == "fail":
                passed = False
                if evt.get("Test"):
                    failed.append({"test": evt["Test"], "package": evt.get("Package", "")})
    return {"passed": passed, "failed_tests": failed}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--gitleaks-outcome", default="")
    ap.add_argument("--sast-report", default="")
    ap.add_argument("--hadolint-report", default="")
    ap.add_argument("--trivy-report", default="")
    ap.add_argument("--sbom-report", default="")
    ap.add_argument("--go-test-report", default="")
    ap.add_argument("--header-probe-report", default="")
    args = ap.parse_args()

    findings = {"phase": args.phase}

    if args.phase == "build_and_scan":
        trivy_json = safe_read_json(args.trivy_report)
        sev_counts = count_trivy_severities(trivy_json)
        hadolint_json = safe_read_json(args.hadolint_report) or []
        findings.update({
            "secrets_found": 1 if args.gitleaks_outcome == "failure" else 0,
            "sast_output": safe_read_text(args.sast_report)[-6000:],
            "dockerfile_lint_issues": hadolint_json if isinstance(hadolint_json, list) else [],
            "dockerfile_lint_passed": len(hadolint_json) == 0 if isinstance(hadolint_json, list) else True,
            "critical_vulns": sev_counts["CRITICAL"],
            "high_vulns": sev_counts["HIGH"],
            "medium_vulns": sev_counts["MEDIUM"],
            "sbom_present": os.path.exists(args.sbom_report) if args.sbom_report else False,
        })
    elif args.phase == "test":
        test_result = parse_go_test_json(args.go_test_report)
        header_result = safe_read_json(args.header_probe_report) or {}
        findings.update({
            "tests_passed": test_result["passed"],
            "failed_tests": test_result["failed_tests"],
            "header_probe_passed": header_result.get("passed", None),
            "missing_headers": header_result.get("missing_headers", []),
        })

    with open(args.out, "w") as f:
        json.dump(findings, f, indent=2)
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
