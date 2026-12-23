# Handling False Positives

A scan finding is not automatically a real problem. This page explains how
to tell the difference and how to suppress a confirmed false positive —
**without** weakening what the pipeline actually catches.

## The rule: suppress the finding, never the scanner

Never disable a whole check (e.g. turning off Trivy, or commenting out a
gate rule) to get past a false positive. Suppress the **specific finding**
by ID, with a reason, so every other real finding of that type still blocks
the pipeline.

## Secrets (Gitleaks) — `.gitleaksignore`

**When it's a real false positive:** a test fixture, example config, or
documentation string that *looks* like a credential pattern but was never a
live secret (e.g. `const exampleApiKey = "sk-FAKE1234..."` in a test file).

**When it's NOT a false positive — act immediately instead:**
- If the string is or ever was a real, working credential — even in old git
  history — **rotate/revoke it at the provider first**, then rewrite git
  history to remove it. Suppressing a real leaked secret just hides it; it
  does not un-leak it. The pipeline's own fix agent refuses to "fix" these
  for this exact reason (see `ai/fix_agent.py`'s secret-finding guard, and
  `02_ai_agents.md`).

**How to suppress a confirmed false positive:**
1. Run Gitleaks locally to get the finding's exact fingerprint:
   ```bash
   gitleaks detect --source . --report-format json --report-path /tmp/out.json
   cat /tmp/out.json | jq '.[].Fingerprint'
   ```
2. Add that fingerprint as a new line in `.gitleaksignore` at the repo root.
3. Commit it in the same PR as the code that triggered the finding, with a
   commit message explaining why it's safe (e.g. "suppress gitleaks FP:
   test fixture key, never a real credential").

Gitleaks reads `.gitleaksignore` automatically — no workflow change needed.

## Vulnerabilities (Trivy) — `.trivyignore`

**When it's a real false positive / acceptable risk:**
- The CVE is in a dependency but the vulnerable code path is never reached
  by this service (e.g. a parser feature we don't use).
- The CVE requires an attack vector this service doesn't expose (e.g. a
  local-only exploit in a container that never runs untrusted local code).
- A fix isn't available yet upstream, and the team has explicitly accepted
  the risk for now.

**When it's NOT a false positive:**
- "It's inconvenient to fix right now" is not a valid suppression reason.
  Open a tracking issue and fix it — don't suppress it.

**How to suppress:**
1. Identify the CVE ID from the Trivy report artifact (`phase1-build-scan-reports` →
   `trivy-report.json`).
2. Add it to `.trivyignore` at the repo root, **with a comment above it**
   explaining who assessed it, when, and why it doesn't apply:
   ```
   CVE-2024-00000
   # Assessed 2026-01-15 by @kanishk: vulnerable function in golang.org/x/net
   # is never called by this service. Re-review when the package is upgraded.
   ```
3. The pipeline already reads `.trivyignore` automatically (wired into the
   Trivy step in `.github/workflows/devsecops-pipeline.yml` via the
   `trivyignores` input).

## Re-reviewing suppressions

Both ignore files should be reviewed periodically — a suppression that made
sense 6 months ago may not still be valid (the package may have been
upgraded, the usage may have changed). Treat every entry as a small piece of
technical debt: it should have a name and a date attached, and someone
should be able to decide later whether it can be removed.

## What AI does and doesn't do here

The AI Fix Agent (`ai/fix_agent.py`) only ever sees **aggregated counts**
(e.g. `critical_vulns: 2`), not individual CVE IDs or secret fingerprints —
so it cannot add or remove a suppression entry on its own, by design.
Triage and suppression is a human judgment call about acceptable risk, and
stays a human-only action — the AI's job stays limited to code fixes for
confirmed real issues.
