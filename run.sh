#!/usr/bin/env bash
# run.sh — one-command startup for the whole AgenticDevSecOps system:
#   - verifies prerequisites (python3, git, docker optional)
#   - sets up the dashboard's virtual environment
#   - makes sure dashboard/.env exists (copies from .env.example if missing,
#     then stops so you can fill in real values the first time)
#   - starts the dashboard (backend + frontend on one port)
#
# This does NOT run the GitHub Actions pipeline itself — that always runs on
# GitHub's servers when you push/dispatch, not locally. This script starts
# the control dashboard that watches and talks to that pipeline.
#
# Usage:
#   ./run.sh            # start the dashboard
#   PORT=9000 ./run.sh  # start it on a different port
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DASHBOARD_DIR="$ROOT_DIR/dashboard"
PORT="${PORT:-8787}"

echo "🛡️  AgenticDevSecOps — starting the control system"
echo "─────────────────────────────────────────────────"

# ---- 1. Prerequisite checks ------------------------------------------------
missing=()
command -v python3 >/dev/null 2>&1 || missing+=("python3")
command -v git >/dev/null 2>&1 || missing+=("git")

if [ ${#missing[@]} -ne 0 ]; then
  echo "❌ Missing required tool(s): ${missing[*]}"
  echo "   Install them and re-run this script."
  exit 1
fi
echo "✅ python3 and git found"

if ! command -v docker >/dev/null 2>&1; then
  echo "⚠️  docker not found — build_image tasks run on GitHub Actions regardless,"
  echo "   but you won't be able to test image builds locally."
fi

# ---- 2. Dashboard environment file -----------------------------------------
if [ ! -f "$DASHBOARD_DIR/.env" ]; then
  if [ -f "$DASHBOARD_DIR/.env.example" ]; then
    cp "$DASHBOARD_DIR/.env.example" "$DASHBOARD_DIR/.env"
    echo ""
    echo "📝 Created dashboard/.env from the example template."
    echo "   Edit it now and set at least:"
    echo "     - GITHUB_TOKEN  (a token with repo + actions read/write)"
    echo "     - GITHUB_REPO   (e.g. Kanishkchahar/AgenticDevSecOps)"
    echo "     - one AI provider key (GEMINI_API_KEY / ANTHROPIC_API_KEY / OPENAI_API_KEY)"
    echo ""
    echo "   Then run ./run.sh again."
    exit 0
  else
    echo "❌ dashboard/.env.example is missing — cannot bootstrap the config file."
    exit 1
  fi
fi
echo "✅ dashboard/.env found"

# ---- 3. Python virtual environment for the dashboard -----------------------
cd "$DASHBOARD_DIR"
if [ ! -d .venv ]; then
  echo "📦 Creating Python virtual environment for the dashboard..."
  python3 -m venv .venv
fi

# shellcheck disable=SC1091
source .venv/bin/activate
echo "📦 Installing/checking dashboard dependencies..."
pip install -q --upgrade pip
pip install -q -r requirements.txt

# ---- 4. Start the dashboard --------------------------------------------
echo ""
echo "─────────────────────────────────────────────────"
echo "🚀 Starting the dashboard at http://localhost:${PORT}"
echo "   (Ctrl+C to stop)"
echo "─────────────────────────────────────────────────"
echo ""

exec uvicorn app:app --host 0.0.0.0 --port "$PORT" --reload
