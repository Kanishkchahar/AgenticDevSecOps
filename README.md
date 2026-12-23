# AgenticDevSecOps — GitHub Actions Edition

[![DevSecOps Pipeline](https://github.com/Kanishkchahar/AgenticDevSecOps/actions/workflows/devsecops-pipeline.yml/badge.svg)](https://github.com/Kanishkchahar/AgenticDevSecOps/actions/workflows/devsecops-pipeline.yml)

> 🖥️ **Want a live dashboard instead of the raw Actions tab?** [`dashboard/`](dashboard/) is a
> self-hosted control panel: live run status, AI pull requests awaiting review, and a chat panel
> to ask questions or dispatch AI tasks. Start it with **`./run.sh`** from the repo root — see
> [`dashboard/README.md`](dashboard/README.md) for configuration details.

> 📚 **New here?** Start at [`docs/00_what_this_is.md`](docs/00_what_this_is.md) — the `docs/`
> folder explains every feature, one file per topic. See [`docs/QUICK_REFERENCE.md`](docs/QUICK_REFERENCE.md)
> for a direct "I want to do X → look at file Y" lookup.

A 4-phase, AI-supervised DevSecOps CI/CD pipeline for the Go service in
`apps/sample-go-app`, running natively on **GitHub Actions**, pushing images
to **Docker Hub**, signing with **Cosign**, and gated by an **OPA** release
policy. Every phase's findings are read by an AI layer (Gemini → Anthropic →
OpenAI fallback chain) that can auto-fix issues on a dedicated branch and
open a PR for human review. You can also hand the AI direct tasks ("write a
Dockerfile", "build an image") via a PR/Issue comment command, a manual
workflow run, or the dashboard chat.

## Hard safety rail (non-negotiable)

- **The AI never pushes to `main` and never merges a PR.** Every AI action —
  auto-fix or on-demand task — lands on a new branch (`ai-fix/...` or
  `ai-task/...`) and opens a PR. A human always reviews and merges.
- **Gitleaks findings are never auto-patched.** A leaked secret must be
  rotated/revoked at its provider and the history rewritten — that is a
  human action. The AI posts an advisory note instead of a code diff.
- **Only repo collaborators can trigger the AI via a comment.** `/ai ...`
  commands are gated by GitHub's `author_association` check, so a random
  commenter on a public repo can't spend your AI budget or open PRs.
- **The release and production phases have manual GitHub Environment gates**
  (`release-approval`, `production-approval`). Configure required reviewers
  on those Environments in your repo settings — GitHub then blocks the job
  until someone approves it.

## Pipeline phases

| Phase | What runs | Gate |
|---|---|---|
| 1. Build & Scan | Gitleaks (secrets), `go vet`/staticcheck (SAST), Hadolint (Dockerfile), Docker build, Syft (SBOM), Trivy (image vulns) | OPA (`allow_phase1`): no secrets, no CRITICAL vulns, ≤5 HIGH, SBOM present, Dockerfile lint clean |
| 2. Test | `go test`, HTTP security-header probe | All tests pass, required security headers present |
| 3. Release | OPA policy eval (`policies/release.rego`, full `allow` rule), AI advisory risk summary, Cosign signing, **manual approval** | OPA `allow == true` + human approval on `release-approval` environment |
| 4. Deploy | Push image to Docker Hub, sign with Cosign, deploy to staging, health check, **manual approval** for production | Staging health check passes + human approval on `production-approval` environment |

On failure, an `ai_fix_<phase>` job runs automatically, asks the AI for a
minimal patch, and opens a PR. Once merged, the same phase re-runs to confirm
the fix actually cleared its own gate — it does not restart the whole
pipeline.

**Gate thresholds live in exactly one place:** `policies/release.rego`.
Phase 1 and Phase 3 both evaluate that same file — see
[`docs/03_policy_as_code.md`](docs/03_policy_as_code.md) for why this
matters and how it's structured.

## Setting it up

### 1. Required repository secrets

Go to **Settings → Secrets and variables → Actions** and add:

| Secret | Purpose |
|---|---|
| `DOCKERHUB_USERNAME` | Docker Hub account for image push |
| `DOCKERHUB_TOKEN` | Docker Hub access token (not your password) |
| `GEMINI_API_KEY` | (optional) Google Gemini — tried first |
| `ANTHROPIC_API_KEY` | (optional) Anthropic Claude — tried second |
| `OPENAI_API_KEY` | (optional) OpenAI — tried third |

At least one AI key is required for the AI-fix / risk-summary / on-demand
task features. `GITHUB_TOKEN` is provided automatically by Actions.

### 2. GitHub Environments (manual gates)

Create these Environments under **Settings → Environments**:
- `release-approval` — add required reviewers. The Phase 3 job pauses here.
- `production-approval` — add required reviewers (can be a different/smaller
  group). The Phase 4 production job pauses here.
- `staging` — optional, no reviewers needed, used for the staging deploy job.

### 3. Branch protection on `main`

Under **Settings → Branches**, protect `main`:
- Require a pull request before merging
- Require status checks (`Phase 1: Build & Scan`, `Phase 2: Test`) to pass
- (Recommended) Require at least 1 approving review
- This is what structurally enforces "the AI can never push straight to main" —
  even if a workflow bug tried to push directly, protection would reject it.

### 4. Push this to your repo

```bash
git init   # only if starting fresh; otherwise skip
git remote add origin https://github.com/Kanishkchahar/AgenticDevSecOps.git
git add .
git commit -m "Add AI-supervised GitHub Actions DevSecOps pipeline"
git push origin main
```

### 5. Start the control dashboard (optional but recommended)

```bash
./run.sh
```

This checks prerequisites, sets up the dashboard's environment on first run
(and stops so you can fill in `dashboard/.env`), then starts it at
http://localhost:8787. See [`dashboard/README.md`](dashboard/README.md) for details.

## Using the AI on demand

**Via PR/Issue comment:**
```
/ai write_dockerfile apps/sample-go-app
/ai build_image apps/sample-go-app myorg/sample-go-app:dev
/ai custom add structured JSON logging to main.go
```

**Via manual dispatch:** go to **Actions → AI On-Demand Task → Run workflow**,
pick the task, fill in `target` / `image_tag` / `instruction`, and run.

**Via the dashboard chat:** just type what you want — see `dashboard/README.md`.

Any path opens a PR on a new `ai-task/...` branch — review and merge it
yourself. See [`docs/AI_COMMANDS.md`](docs/AI_COMMANDS.md) for the full
command reference and [`docs/04_on_demand_ai.md`](docs/04_on_demand_ai.md)
for how it works under the hood.

## Handling false positives

See [`docs/FALSE_POSITIVES.md`](docs/FALSE_POSITIVES.md) for how to suppress
a confirmed false positive using `.gitleaksignore` / `.trivyignore` — never
by disabling a check.

## Local testing

```bash
cd apps/sample-go-app
go test ./...
go build -o /tmp/sample-go-app .
docker build -t sample-go-app:local .
docker run --rm -p 8080:8080 sample-go-app:local
curl -i http://localhost:8080/healthz
```

## Repository layout

```
run.sh                                      One-command startup for the control dashboard
.github/workflows/devsecops-pipeline.yml   Main 4-phase pipeline
.github/workflows/ai-on-demand-task.yml    Comment-command + manual AI task runner
.github/scripts/                           Supporting Python/shell used by the workflows
ai/provider.py                             Multi-provider AI client (Gemini/Anthropic/OpenAI)
ai/fix_agent.py                            Reads phase findings, proposes a minimal diff
ai/risk_agent.py                           Advisory-only release risk summary (never approves)
ai/task_agent.py                           Executes on-demand tasks (Dockerfile, build, custom)
apps/sample-go-app/                        Example Go service + Dockerfile + tests
dashboard/                                 Self-hosted web dashboard + chat panel (start with ./run.sh)
policies/release.rego                      OPA release gate policy — single source of truth for thresholds
docs/                                      One file per topic — start at docs/00_what_this_is.md
```
