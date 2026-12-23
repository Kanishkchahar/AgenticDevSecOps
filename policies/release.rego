package policies.release

import rego.v1

# Single source of truth for every gate threshold in the pipeline. Phase 1's
# own gate (Build & Scan) and Phase 3's release gate both evaluate THIS file
# — never duplicate a threshold in Python. Add or change a number here once
# and both phases pick it up automatically.
#
# NOTE: image signing happens AFTER the release gate (in the Deploy phase,
# once the image is actually pushed to a registry — Cosign can't sign
# something that doesn't exist in a registry yet). So this policy
# intentionally does not gate on "image_signed"; signing is enforced
# structurally by pipeline order, not by this policy input.

# ---- Inputs expected (passed as JSON via `opa eval -i report.json`) ----
# {
#   "secrets_found": 0,
#   "critical_vulns": 0,
#   "high_vulns": 0,
#   "sbom_present": true,
#   "dockerfile_lint_passed": true,
#   "tests_passed": true
# }
# Phase 1 (Build & Scan) supplies the first 5 fields; "tests_passed" is not
# yet known at that point and is simply absent from its input — the
# phase1-only rules below never reference it.

# ---------------------------------------------------------------------------
# Phase 1 (Build & Scan) gate — evaluated right after the scans, before Test
# or Release even run. Checks only what Phase 1 itself produces.
# ---------------------------------------------------------------------------

default allow_phase1 := false

allow_phase1 if {
	count(deny_reasons_phase1) == 0
}

deny_reasons_phase1 contains msg if {
	input.secrets_found > 0
	msg := sprintf("%d secret(s) detected by Gitleaks — must be rotated and history rewritten before release", [input.secrets_found])
}

deny_reasons_phase1 contains msg if {
	input.critical_vulns > 0
	msg := sprintf("%d CRITICAL vulnerability(ies) found in image/dependency scan", [input.critical_vulns])
}

deny_reasons_phase1 contains msg if {
	input.high_vulns > 5
	msg := sprintf("%d HIGH vulnerabilities found, exceeds threshold of 5", [input.high_vulns])
}

deny_reasons_phase1 contains msg if {
	input.sbom_present == false
	msg := "No SBOM was generated for this build"
}

deny_reasons_phase1 contains msg if {
	input.dockerfile_lint_passed == false
	msg := "Dockerfile failed lint/security checks (Hadolint)"
}

# ---------------------------------------------------------------------------
# Phase 3 (Release) gate — the full gate, evaluated once Build & Scan AND
# Test have both already passed. Re-checks the SAME phase-1 fields (defense
# in depth against a branch that skipped Phase 1's own gate call) by
# REFERENCING deny_reasons_phase1 above — never by re-listing the rules —
# plus the one field only Test produces: tests_passed.
# ---------------------------------------------------------------------------

default allow := false

allow if {
	count(deny_reasons) == 0
}

deny_reasons contains msg if {
	some msg in deny_reasons_phase1
}

deny_reasons contains msg if {
	input.tests_passed == false
	msg := "Go test suite did not pass"
}
