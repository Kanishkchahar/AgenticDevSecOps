#!/usr/bin/env bash
# open_ai_fix_pr.sh — commits whatever the AI agent changed in the working
# tree to a NEW branch and opens a PR against main. NEVER pushes to main,
# NEVER merges. A human always reviews and merges from GitHub.
#
# Usage: open_ai_fix_pr.sh <label> <summary_json_path> [branch_name]
#
# Writes PR_URL to $GITHUB_OUTPUT (when running inside a workflow step with
# `id:` set) so the calling workflow can link directly to the PR in a
# follow-up comment instead of just saying "check the repo".
set -euo pipefail

LABEL="${1:?label required}"
SUMMARY_JSON="${2:?summary json path required}"
BRANCH="${3:-ai-fix/${LABEL}-${GITHUB_RUN_ID:-local}}"

git config user.name "agentic-devsecops-ai[bot]"
git config user.email "agentic-devsecops-ai[bot]@users.noreply.github.com"

# If we're not already on a dedicated branch, create one now.
CURRENT_BRANCH="$(git rev-parse --abbrev-ref HEAD)"
if [ "$CURRENT_BRANCH" = "main" ]; then
  git checkout -b "$BRANCH"
fi

emit_output() {
  # Safe no-op outside a GitHub Actions step (e.g. local testing).
  if [ -n "${GITHUB_OUTPUT:-}" ]; then
    echo "pr_url=$1" >> "$GITHUB_OUTPUT"
    echo "pr_opened=$2" >> "$GITHUB_OUTPUT"
  fi
}

if git diff --quiet && git diff --cached --quiet; then
  echo "No file changes to commit for '$LABEL'. AI may have produced an advisory-only result."
  MESSAGE="$(python3 -c "import json;print(json.load(open('$SUMMARY_JSON')).get('message','No message'))" 2>/dev/null || echo "No message")"
  echo "AI message: $MESSAGE"
  emit_output "" "false"
  exit 0
fi

git add -A
git commit -m "AI fix: ${LABEL}

Automated change proposed by the DevSecOps AI agent.
This commit was created on a dedicated branch and requires human review
before merge. The AI never pushes to main and never merges."

git push origin "HEAD:${BRANCH}" --force-with-lease

PR_BODY="$(cat "$SUMMARY_JSON" 2>/dev/null || echo 'AI-proposed change. Review before merging.')

---
⚠️ **This PR was opened automatically by the AI agent. It has NOT been reviewed by a human and must NOT be auto-merged.** Review the diff carefully before approving."

# Reuse an existing open PR for this branch if one already exists (e.g. a
# re-run after a prior failed push), instead of erroring out.
EXISTING_PR_URL="$(gh pr view "$BRANCH" --json url --jq .url 2>/dev/null || true)"
if [ -n "$EXISTING_PR_URL" ]; then
  echo "PR already exists for branch '$BRANCH': $EXISTING_PR_URL"
  emit_output "$EXISTING_PR_URL" "true"
  exit 0
fi

PR_URL="$(gh pr create \
  --title "AI fix: ${LABEL}" \
  --body "$PR_BODY" \
  --base main \
  --head "$BRANCH")"

echo "Opened PR: $PR_URL"
emit_output "$PR_URL" "true"
