"""Optional AI review via an OpenAI-compatible chat completions API.

Enabled only when ``OPENAI_API_KEY`` is set in the environment. The key
is read from the environment at call time and never stored or logged.
Any failure (network, HTTP, malformed response) degrades gracefully to
heuristics-only mode with an explanatory note in the report.
"""

from __future__ import annotations

import json
import os
import urllib.request
from dataclasses import dataclass
from http.client import HTTPException

DEFAULT_MODEL = "gpt-4o-mini"
DEFAULT_BASE_URL = "https://api.openai.com/v1"
_MAX_DIFF_CHARS = 60_000

_SYSTEM_PROMPT = (
    "You are a senior code reviewer helping open-source maintainers. "
    "Review the pull request diff. Focus on correctness bugs, security "
    "issues, and missing tests. Be concise: bullet points grouped by "
    "file, most important first. If the diff looks fine, say so briefly. "
    "Do not repeat secrets verbatim if any appear."
)


@dataclass
class AIReview:
    text: str | None
    note: str  # human-readable status for the report


def ai_review(diff_text: str, timeout: float = 60.0) -> AIReview:
    """Return an AI review, or ``text=None`` with a note explaining why."""
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        return AIReview(None, "AI review skipped: OPENAI_API_KEY not set (heuristics-only mode).")
    model = os.environ.get("REVIEWHAWK_MODEL", DEFAULT_MODEL)
    base_url = os.environ.get("OPENAI_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
    truncated = diff_text[:_MAX_DIFF_CHARS]
    payload = json.dumps(
        {
            "model": model,
            "messages": [
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": f"Review this diff:\n\n{truncated}"},
            ],
            "temperature": 0.2,
        }
    ).encode("utf-8")
    try:
        request = urllib.request.Request(
            f"{base_url}/chat/completions",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
        content = data["choices"][0]["message"]["content"]
        if not isinstance(content, str):
            raise TypeError("expected a text completion")
        text = content.strip()
    except (HTTPException, OSError, KeyError, IndexError, TypeError, ValueError) as exc:
        return AIReview(
            None, f"AI review unavailable ({type(exc).__name__}); falling back to heuristics only."
        )
    if not text:
        return AIReview(
            None, "AI review returned an empty response; falling back to heuristics only."
        )
    return AIReview(text, f"AI review generated with model `{model}`.")
