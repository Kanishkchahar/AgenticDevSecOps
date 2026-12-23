# On-Demand AI Access

## The problem it solves

Waiting for the pipeline to fail before the AI does anything is purely
reactive. Sometimes you just want to ask for something — "write a
Dockerfile for this service", "build the image", "add logging to main.go"
— without waiting for a failure to trigger it.

## Two trigger paths, one system

Both paths route through the exact same `ai/task_agent.py` and the exact
same `.github/workflows/ai-on-demand-task.yml` workflow — this is
deliberately **one system with two doors**, not two parallel AI systems to
keep in sync.

### 1. PR/Issue comment command

```
/ai write_dockerfile apps/sample-go-app
/ai build_image apps/sample-go-app myorg/sample-go-app:dev
/ai custom add structured JSON logging to main.go
```

Good for: you're already looking at a PR or Issue and want something done
in that context.

### 2. Manual workflow dispatch

From the Actions tab → **AI On-Demand Task** → **Run workflow** → pick the
task, fill in `target` / `image_tag` / `instruction`.

Good for: no PR/Issue needs to be open; you're working from the Actions
tab or the dashboard directly.

Either path opens a PR on a new `ai-task/...` branch — review and merge it
yourself (see `02_ai_agents.md` for the full safety rail).

## Why the comment trigger needed security hardening

A PR comment that can trigger AI actions is a real attack surface. Without
guards, anyone who can comment on a public repo could:
- Spend your AI provider budget by spamming `/ai` commands
- Attempt to inject arbitrary instructions into the pipeline via a crafted
  comment body

Two specific protections were added:

1. **Authorization check** — only commenters with `author_association` of
   `OWNER`, `MEMBER`, or `COLLABORATOR` can trigger a command. A random
   drive-by commenter's `/ai` text is simply ignored.
2. **No raw string interpolation of the comment body** — the comment text
   is passed through an environment variable (`COMMENT_BODY`) rather than
   spliced directly into a script string with `${{ github.event.comment.body }}`.
   Splicing untrusted text directly into a script is a classic
   script-injection vulnerability; reading it from an env var at runtime
   closes that door.
3. **Path validation** — a `target` path like `../../etc` is rejected
   outright, so a comment command can never point the agent outside the
   repo checkout.

## What you'll see when you use it

1. A 👀 reaction on your comment (acknowledges it was received)
2. A "🤖 On it…" progress comment with a link to the running job
3. A follow-up comment with ✅/❌/⚠️ status, what changed, and a direct link
   to review the opened PR

See `AI_COMMANDS.md` for the exact command syntax reference.
