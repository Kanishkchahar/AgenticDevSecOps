# What This Project Is

AgenticDevSecOps is a GitHub Actions CI/CD pipeline for a Go web service,
with two things most pipelines don't have:

1. **Real security scanning at every stage** — not just "run tests", but
   secret detection, static analysis, dependency/image vulnerability
   scanning, policy-as-code gating, and image signing.
2. **An AI layer supervising the whole thing** — it reads what the security
   tools find, can propose fixes, summarizes risk for human reviewers, and
   can be told to do specific tasks on demand (by PR comment, manual
   dispatch, or a chat dashboard) — all while being structurally unable to
   push to `main` or merge anything itself.

## Why GitHub Actions specifically

The project lives in a GitHub repo (`Kanishkchahar/AgenticDevSecOps`), so
building the pipeline natively on GitHub Actions means:
- No separate CI service account or webhook bridge to maintain
- PR comments, Issue comments, and `workflow_dispatch` are all first-class,
  already-authenticated triggers
- `GITHUB_TOKEN` is injected automatically with scoped permissions — no
  extra secret to manage just to let the pipeline talk to its own repo

## Where to go next

This `docs/` folder has one file per topic:

| File | Covers |
|---|---|
| [`01_pipeline_phases.md`](01_pipeline_phases.md) | The 4 pipeline phases, what each one checks, and why |
| [`02_ai_agents.md`](02_ai_agents.md) | Every AI component, what problem it solves, and the safety rail |
| [`03_policy_as_code.md`](03_policy_as_code.md) | How OPA gates releases and why it's the single source of truth |
| [`04_on_demand_ai.md`](04_on_demand_ai.md) | How to tell the AI to do something right now (comment or dispatch) |
| [`05_dashboard.md`](05_dashboard.md) | The self-hosted web dashboard and chat panel |
| `AI_COMMANDS.md` | Exact `/ai` command syntax — quick reference |
| `FALSE_POSITIVES.md` | How to suppress a confirmed false positive correctly |
| [`QUICK_REFERENCE.md`](QUICK_REFERENCE.md) | "I want to do X → look at file Y" lookup table |
