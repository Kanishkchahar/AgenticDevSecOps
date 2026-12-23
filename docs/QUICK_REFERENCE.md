# Quick Reference — "I want to..."

| I want to... | Look at |
|---|---|
| Understand what the whole project does | [`00_what_this_is.md`](00_what_this_is.md) |
| Understand what each scan/tool does and why | [`01_pipeline_phases.md`](01_pipeline_phases.md) |
| Understand the AI agents and the safety rail | [`02_ai_agents.md`](02_ai_agents.md) |
| Change a gate threshold | `policies/release.rego` — the only place thresholds live (see [`03_policy_as_code.md`](03_policy_as_code.md)) |
| Tell the AI to do something right now | [`AI_COMMANDS.md`](AI_COMMANDS.md) for syntax, [`04_on_demand_ai.md`](04_on_demand_ai.md) for how it works |
| Suppress a false positive correctly | [`FALSE_POSITIVES.md`](FALSE_POSITIVES.md) |
| Add a new on-demand AI task | `ai/task_agent.py` (add to the task vocabulary) + `.github/workflows/ai-on-demand-task.yml` (add the choice) |
| Change what the dashboard shows | `dashboard/static/` (frontend) + `dashboard/app.py` (backend API) — see [`05_dashboard.md`](05_dashboard.md) |
| Start the dashboard | `./run.sh` from the repo root |
