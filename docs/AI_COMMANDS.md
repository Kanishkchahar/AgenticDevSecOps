# Talking to the Pipeline's AI

Quick reference for everything you can ask the AI agent to do, right from a
GitHub comment or the Actions tab. No YAML editing, no local setup needed.

## From a PR or Issue comment

Only people with **write access or higher** to this repo can trigger these
(owner / member / collaborator) — a random commenter cannot spend your AI
budget or open PRs on your behalf.

| Command | What happens |
|---|---|
| `/ai write_dockerfile apps/sample-go-app` | AI writes/updates the Dockerfile for that path, following the pipeline's security rules (multi-stage, non-root, no `latest` tag, minimal base) |
| `/ai build_image apps/sample-go-app myorg/sample-go-app:dev` | AI runs `docker build` with that tag (path and tag are optional — defaults to `apps/sample-go-app`) |
| `/ai custom <describe what you want>` | Free-form — e.g. `/ai custom add structured JSON logging to main.go`. AI proposes a minimal diff |

**What you'll see:**
1. A 👀 reaction on your comment (acknowledges it was received)
2. A "🤖 On it..." progress comment with a link to the running job
3. A follow-up comment with ✅/❌/⚠️ status, what changed, and **a direct link to review the PR**

**What never happens:** the AI never merges, never pushes to `main`, and
never touches a secret directly — a leaked-secret finding always gets a
human-rotation note instead of a code patch.

## From the Actions tab (no comment needed)

Go to **Actions → AI On-Demand Task → Run workflow**, pick:
- **task**: `write_dockerfile`, `build_image`, or `custom`
- **target**: the path to work on (default `apps/sample-go-app`)
- **image_tag**: only used for `build_image`
- **instruction**: only used for `custom` — describe what you want

Same result: a PR opened on a new branch for you to review.

## From the dashboard

The same three task types are available as Quick Action buttons, or via
plain-language chat ("write a Dockerfile for apps/sample-go-app", "build
the image") — see `05_dashboard.md`. The dashboard dispatches the exact
same workflow as the comment/Actions paths above.

## Reading pipeline results without digging through logs

Every pipeline run writes a **Pipeline Summary** right at the top of the
Actions run page — a one-glance table of all 4 phases with ✅/❌/⏭️ status
and pointers to the right artifact or PR when something needs your
attention.

## If a phase fails

You don't have to do anything manually — the matching `ai_fix_<phase>` job
runs automatically, and if the AI can produce a safe fix, it opens a PR.
Review it, merge if it looks right, and the same phase re-runs automatically
to confirm the fix actually worked.
