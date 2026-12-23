# The AI Agents

Four AI components, each with one job. None of them can push to `main` or
merge anything — that's covered in the safety rail section below.

## `ai/provider.py` — the shared AI client

**Problem it solves:** If your only AI provider has an outage or you hit a
rate limit, the whole supervision layer goes dark.

**How it works:** a fallback chain — Gemini → Anthropic → OpenAI. Whichever
provider has a working API key configured is tried first in that order; if
a call fails, the next provider is tried automatically.

**Why built this way:** no vendor lock-in, no single point of failure. Every
other AI component calls through this one client instead of talking to a
provider directly.

## `ai/fix_agent.py` — proposes fixes for failed scans

**Problem it solves:** A failed scan tells you *what* is wrong but not
always how to fix it quickly, and manually patching every CI failure is
slow.

**How it works:** reads structured findings (not raw logs) and asks the AI
for the **smallest possible diff** that resolves them. The prompt is
deliberately narrow — fix *this* finding, nothing else — to avoid scope
creep in an automated patch.

**Important exception:** a secret-leak finding from Gitleaks is **never**
auto-patched. Rotating a credential is a human action (revoke it at the
provider, then rewrite git history) — not something a code diff can do. The
Fix Agent detects this case and posts an advisory note instead of
attempting a patch.

## `ai/risk_agent.py` — summarizes risk for the human approver

**Problem it solves:** A human approver at the Release gate shouldn't have
to read 5 raw JSON reports to decide if a build is safe to ship.

**How it works:** produces a plain-language summary from the same data OPA
evaluated at the Release gate.

**Why advisory-only:** it is explicitly prompted to never output an
approve/deny verdict — only a summary. The actual gate decision comes from
OPA (deterministic) plus a human's approval click. A model should inform a
decision, not make a shipping decision alone.

## `ai/task_agent.py` — does a specific task on request

**Problem it solves:** Sometimes you want the AI to do something specific
right now ("write a Dockerfile", "build this image") rather than wait for
it to react to a failure.

**How it works:** a small, fixed vocabulary of tasks:
- `write_dockerfile` — generates/updates a Dockerfile for a target path
- `build_image` — runs a Docker build against the current Dockerfile
- `custom` — a free-form instruction, still constrained to produce a diff

**Why a fixed vocabulary instead of open-ended execution:** bounded enough
that you can reason about what the agent can and can't do, and test each
task type independently.

Triggered two ways — see `04_on_demand_ai.md` for details:
- A `/ai <task>` comment on a PR or Issue
- Manual `workflow_dispatch` from the Actions tab (or the dashboard)

## The hard safety rail (applies to all 4 components above)

An AI with write access to a repo is dangerous if it can push to `main` or
merge its own changes — a bad patch could land unreviewed. So, by
construction:

1. **Every agent's output lands on a new branch**, never `main`.
2. **A PR is opened automatically; nothing merges it automatically.** A
   human reviews and merges, or doesn't.
3. **Secret leaks are never auto-patched** (see `fix_agent.py` above) —
   only ever an advisory note.
4. **The Risk Agent never approves or denies** — only summarizes.
5. **Both Release and Production have separate manual GitHub Environment
   gates** that no AI component can click through.

This rail isn't a setting you can accidentally turn off — it's how the
agents are invoked (branch + PR, nothing more), not a check they could
choose to skip.
