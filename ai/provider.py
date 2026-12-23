#!/usr/bin/env python3
"""
Multi-provider AI client used by every AI step in the pipeline.

Fallback chain: Gemini -> Anthropic -> OpenAI (first provider with a
configured API key wins; if a call fails, the next provider is tried).

This module has ZERO pipeline-specific logic. It just answers:
    ai_complete(system_prompt, user_prompt, json_mode=False) -> str
"""
import json
import os
import sys
import urllib.request
import urllib.error


class ProviderError(Exception):
    pass


def _post_json(url, headers, payload, timeout=90):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise ProviderError(f"HTTP {e.code}: {body[:500]}")
    except Exception as e:
        raise ProviderError(str(e))


def _call_gemini(system_prompt, user_prompt, json_mode):
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        return None
    model = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {"temperature": 0.2},
    }
    if json_mode:
        payload["generationConfig"]["responseMimeType"] = "application/json"
    result = _post_json(url, {"Content-Type": "application/json"}, payload)
    try:
        return result["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError) as e:
        raise ProviderError(f"Unexpected Gemini response shape: {e}")


def _call_anthropic(system_prompt, user_prompt, json_mode):
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return None
    model = os.environ.get("ANTHROPIC_MODEL", "claude-3-5-sonnet-20241022")
    url = "https://api.anthropic.com/v1/messages"
    headers = {
        "Content-Type": "application/json",
        "x-api-key": key,
        "anthropic-version": "2023-06-01",
    }
    prompt = user_prompt
    if json_mode:
        prompt += "\n\nRespond with ONLY valid JSON, no markdown fences, no commentary."
    payload = {
        "model": model,
        "max_tokens": 4096,
        "system": system_prompt,
        "messages": [{"role": "user", "content": prompt}],
    }
    result = _post_json(url, headers, payload)
    try:
        return result["content"][0]["text"]
    except (KeyError, IndexError) as e:
        raise ProviderError(f"Unexpected Anthropic response shape: {e}")


def _call_openai(system_prompt, user_prompt, json_mode):
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        return None
    model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
    url = "https://api.openai.com/v1/chat/completions"
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {key}"}
    payload = {
        "model": model,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    result = _post_json(url, headers, payload)
    try:
        return result["choices"][0]["message"]["content"]
    except (KeyError, IndexError) as e:
        raise ProviderError(f"Unexpected OpenAI response shape: {e}")


_PROVIDERS = [
    ("gemini", _call_gemini),
    ("anthropic", _call_anthropic),
    ("openai", _call_openai),
]


def ai_complete(system_prompt, user_prompt, json_mode=False, verbose=True):
    """
    Try each configured provider in order (Gemini -> Anthropic -> OpenAI).
    Returns the first successful text response. Raises ProviderError if
    every configured provider fails, or if none are configured.
    """
    errors = []
    tried_any = False
    for name, fn in _PROVIDERS:
        try:
            out = fn(system_prompt, user_prompt, json_mode)
        except ProviderError as e:
            tried_any = True
            errors.append(f"{name}: {e}")
            if verbose:
                print(f"::warning::AI provider '{name}' failed: {e}", file=sys.stderr)
            continue
        if out is None:
            continue  # not configured, skip silently
        tried_any = True
        if verbose:
            print(f"AI provider used: {name}", file=sys.stderr)
        return out.strip()

    if not tried_any:
        raise ProviderError(
            "No AI provider configured. Set one of GEMINI_API_KEY, "
            "ANTHROPIC_API_KEY, OPENAI_API_KEY as a repo/environment secret."
        )
    raise ProviderError("All configured AI providers failed:\n" + "\n".join(errors))


def ai_complete_json(system_prompt, user_prompt):
    """Call ai_complete in json_mode and parse the result, stripping markdown fences."""
    raw = ai_complete(system_prompt, user_prompt, json_mode=True)
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("```")[1]
        if cleaned.startswith("json"):
            cleaned = cleaned[4:]
    return json.loads(cleaned.strip())
