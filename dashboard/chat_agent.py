"""
chat_agent.py — the dashboard's chat brain.

Two modes, decided per message:
  1. ACTION  — the user wants the AI to DO something ("write a dockerfile",
     "build the image", "add logging to main.go"). Parsed into the same
     task vocabulary as the /ai comment commands (write_dockerfile,
     build_image, custom) and dispatched via the GitHub API — reusing the
     exact same ai-on-demand-task.yml workflow, so there is one system,
     not two.
  2. QUESTION — the user is asking about current pipeline state ("is the
     release phase green?", "what did the AI fix last time?"). Answered
     read-only from live GitHub data, with an AI call to phrase the answer
     naturally when the question needs interpretation.

Classification is done with a lightweight AI call (cheap, fast) rather than
brittle keyword matching, falling back to a keyword heuristic if no AI
provider is configured.
"""
import json
import re
import sys
from pathlib import Path
from typing import Optional

# Reuse the exact same multi-provider AI client the pipeline's own agents use.
PIPELINE_AI_DIR = Path(__file__).resolve().parent.parent / "ai"
sys.path.insert(0, str(PIPELINE_AI_DIR))
from provider import ai_complete, ai_complete_json, ProviderError  # noqa: E402

ACTION_KEYWORDS = ("write", "create", "generate", "build", "fix", "add", "make", "run", "deploy")
TASK_CHOICES = ("write_dockerfile", "build_image", "custom")

CLASSIFY_SYSTEM_PROMPT = """You are the intent router for a DevSecOps pipeline dashboard chat.
Classify the user's message into ONE action or a question, and extract the fields needed to act.

Return ONLY JSON matching this exact shape:
{
  "intent": "action" | "question",
  "task": "write_dockerfile" | "build_image" | "custom" | null,
  "target": "<path like apps/sample-go-app, or empty>",
  "image_tag": "<tag like myorg/app:dev, or empty>",
  "instruction": "<free text for custom tasks, or empty>"
}

Rules:
- "action" means the user wants something DONE (write a file, build an image, fix/add/change code).
- "question" means the user is asking ABOUT pipeline state, history, or explanations — nothing to execute.
- task=write_dockerfile for requests to write/update a Dockerfile.
- task=build_image for requests to build/push a docker image.
- task=custom for any other code-change request (then put the full ask in "instruction").
- Default target to "apps/sample-go-app" if the user doesn't name a path.
- If intent is "question", task/target/image_tag/instruction should be null/empty.
"""


def _keyword_fallback(message: str) -> dict:
    """No AI provider configured — fall back to a simple heuristic."""
    msg = message.lower()
    if "dockerfile" in msg and any(k in msg for k in ("write", "create", "generate", "update")):
        target_match = re.search(r"(apps/[\w\-/]+)", message)
        return {"intent": "action", "task": "write_dockerfile", "target": target_match.group(1) if target_match else "apps/sample-go-app", "image_tag": "", "instruction": ""}
    if "image" in msg and "build" in msg:
        target_match = re.search(r"(apps/[\w\-/]+)", message)
        tag_match = re.search(r"([\w\-./]+:[\w\-.]+)", message)
        return {"intent": "action", "task": "build_image", "target": target_match.group(1) if target_match else "apps/sample-go-app", "image_tag": tag_match.group(1) if tag_match else "", "instruction": ""}
    if any(k in msg for k in ACTION_KEYWORDS) and "?" not in message:
        return {"intent": "action", "task": "custom", "target": "apps/sample-go-app", "image_tag": "", "instruction": message}
    return {"intent": "question", "task": None, "target": "", "image_tag": "", "instruction": ""}


def classify_message(message: str) -> dict:
    try:
        result = ai_complete_json(CLASSIFY_SYSTEM_PROMPT, f"User message: {message}")
        if result.get("intent") not in ("action", "question"):
            raise ValueError("invalid intent")
        return result
    except (ProviderError, ValueError, json.JSONDecodeError):
        return _keyword_fallback(message)


ANSWER_SYSTEM_PROMPT = """You are a helpful DevSecOps pipeline assistant embedded in a dashboard.
Answer the user's question using ONLY the pipeline status data provided — don't invent run
numbers, statuses, or PR details that aren't in the data. If the data doesn't contain the answer,
say so plainly and suggest where to look (e.g. "check the Release phase job log"). Keep answers
short (2-5 sentences) and conversational. Never claim to have merged, deployed, or approved
anything — you are read-only for status questions."""


def answer_question(message: str, status_snapshot: dict) -> str:
    """Answer a read-only question using live pipeline data as grounding context."""
    user_prompt = f"""User question: {message}

Current pipeline status data (JSON):
{json.dumps(status_snapshot, indent=2)[:6000]}
"""
    try:
        return ai_complete(ANSWER_SYSTEM_PROMPT, user_prompt, json_mode=False)
    except ProviderError as e:
        return (
            f"I can't reach an AI provider right now ({e}), so I can't phrase a natural answer. "
            "Here's the raw status data instead:\n\n```json\n"
            + json.dumps(status_snapshot, indent=2)[:3000]
            + "\n```"
        )
