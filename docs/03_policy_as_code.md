# Policy-as-Code (OPA)

## The problem it solves

Gate thresholds ("block the release if there are more than 5 HIGH
vulnerabilities") used to be duplicated — once in Python (Phase 1's gate
script) and once in Rego (Phase 3's release policy). Any change to a
threshold had to be made in both places, and forgetting one meant Phase 1
and Phase 3 could silently disagree about what "safe to ship" means.

## The fix: one policy file, two layers

`policies/release.rego` now has two rule sets that **reference** each
other rather than duplicating logic:

- `deny_reasons_phase1` — the 5 rules Phase 1 owns: secrets found, critical
  vulns, high vulns over threshold, missing SBOM, failed Dockerfile lint.
- `deny_reasons` (the full Phase 3 gate) — includes `deny_reasons_phase1`
  by reference (`some msg in deny_reasons_phase1`), then adds the one rule
  only Phase 2 can supply: `tests_passed`.

Change a number — say, raise the HIGH vuln limit from 5 to 8 — and it's
correct in **both** phases automatically. There is exactly one place each
threshold lives.

## Why OPA instead of more if-statements

Policy as actual code (a `.rego` file) is:
- **Testable** — you can run `opa eval` against sample input and check the
  result, the same way you'd unit test any other logic.
- **Versionable and reviewable** — a threshold change shows up as a normal,
  readable diff in a PR, not buried inside a shell script's `if` chain.
- **Reusable** — the same file backs both Phase 1's and Phase 3's gates.

## How each phase calls it

**Phase 1** (`build_and_scan` job):
1. `gate_check.py --phase build_and_scan` writes the OPA input JSON (just
   the fields Phase 1 produces — no threshold logic in this script anymore)
2. `opa eval ... "data.policies.release.allow_phase1"` makes the actual
   pass/fail decision
3. The job fails if `allow_phase1` is `false`, with reasons from
   `deny_reasons_phase1` printed to the log

**Phase 3** (`release` job):
1. `build_policy_input.py` combines Phase 1's and Phase 2's findings into
   one input JSON
2. `opa eval ... "data.policies.release.allow"` evaluates the full gate
3. The AI Risk Agent reads the same input to write its summary (see
   `02_ai_agents.md`)

## False positives — suppressing without weakening the check

Real scanners produce false positives: a test fixture that happens to look
like an API key pattern, or a CVE in a code path your app never calls.
Blocking the pipeline on those forever — or disabling the whole scanner to
get past one — is the wrong trade-off.

- **`.gitleaksignore`** — suppress a specific secret finding by its
  fingerprint. Gitleaks reads this file automatically.
- **`.trivyignore`** — suppress a specific CVE ID. Wired into the Trivy
  scan step via its `trivyignores` input.

Every suppression requires a human-written reason in a comment above the
entry — see `FALSE_POSITIVES.md` for the full triage process, including how
to get the exact fingerprint/CVE ID to suppress.

**The AI never touches these files.** The Fix Agent only ever sees
aggregated counts (`critical_vulns: 2`), never individual CVE IDs or secret
fingerprints — triage and suppression stays a human-only judgment call
about acceptable risk.
