# The 4 Pipeline Phases

Every push or PR runs through 4 phases, each gating the next.

## Phase 1: Build & Scan

**Problem it solves:** Code could contain leaked secrets, bad patterns,
insecure Dockerfiles, or vulnerable dependencies — and you want to know
*before* anything ships, not after.

**Tools used:**
| Tool | Job |
|---|---|
| Gitleaks | Secret detection (API keys, tokens, credentials in code/history) |
| `go vet` + staticcheck | Go static analysis (SAST) |
| Hadolint | Dockerfile lint/security checks |
| Syft | Generates an SBOM (Software Bill of Materials) |
| Trivy | Scans the built image for known CVEs |

**Why these tools:** each is the de-facto standard for its specific job —
no single scanner covers all 5 concerns, so the phase chains purpose-built
tools rather than relying on one weaker "do everything" scanner.

**Gate:** evaluated via OPA (`policies/release.rego`, rule `allow_phase1`)
— see `03_policy_as_code.md`. Blocks on: any secret found, any CRITICAL
vuln, more than 5 HIGH vulns, missing SBOM, or failed Dockerfile lint.

## Phase 2: Test

**Problem it solves:** Passing scans doesn't mean the app actually works,
or that it's not accidentally missing basic HTTP security headers
(clickjacking, MIME-sniffing protection, etc.).

**Tools used:**
| Tool | Job |
|---|---|
| `go test` | Go's built-in test runner |
| Custom header-probe script (`.github/scripts/header_probe.py`) | Checks a running instance for required security headers |

**Why a custom script for headers:** no off-the-shelf tool checks *this
app's* specific header requirements against a running instance — it's
~30 lines, not worth adding a dependency for.

**Gate:** evaluated directly in Python (`gate_check.py`, `--phase test`) —
this is intentionally NOT routed through OPA, because pass/fail on Go
tests isn't a "release readiness" policy decision, it's a mechanical
build fact.

## Phase 3: Release

**Problem it solves:** Even if every automated check passes, someone
should make a human judgment call before anything ships — and that
decision should be based on one clear picture of risk, not 5 scattered
tool outputs.

**Tools used:**
| Tool | Job |
|---|---|
| OPA | Full policy gate (re-checks Phase 1's rules + Phase 2's test result) |
| AI Risk Agent (`ai/risk_agent.py`) | Plain-language risk summary for the human reviewer |
| GitHub Environment (`release-approval`) | Manual approval gate |

**Why OPA + AI together:** OPA makes the pass/fail decision (deterministic,
testable, versionable). The AI Risk Agent doesn't make a decision at all —
it summarizes the same data into something a human can read in 10 seconds
instead of opening 5 JSON files. See `02_ai_agents.md` for why the AI is
advisory-only here.

## Phase 4: Deploy

**Problem it solves:** Images need to go somewhere real, be provably
untampered, and reach production only after a second, stricter human
checkpoint.

**Tools used:**
| Tool | Job |
|---|---|
| Docker Hub | Container registry |
| Cosign | Keyless (OIDC) image signing |
| GitHub Environment (`production-approval`) | Second manual approval gate |

**Why two separate approval gates:** "ready to release" and "ready for
production traffic" are different questions, and potentially different
approvers. Cosign specifically because it's the current standard for
signing without needing to manage and rotate a private signing key
yourself.

**Ordering note:** signing happens here, *after* the image is actually
pushed to Docker Hub — not in Phase 3 — because Cosign can't sign
something that doesn't exist in a registry yet.
