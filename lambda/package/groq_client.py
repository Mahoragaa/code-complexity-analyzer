"""
groq_client.py
--------------
Handles all communication with the Groq API.
Uses llama-3.3-70b-versatile — fast, free, excellent at code analysis.

Drop-in replacement for gemini_client.py — same interface, same output schema.
"""

import json
import logging
import os

from groq import Groq

from prompt_builder import SYSTEM_PROMPT, build_user_message

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------

class GroqError(Exception):
    """Raised when the Groq API call fails for any reason."""


class MalformedResponseError(GroqError):
    """Raised when the model returns text that is not valid JSON."""


# ---------------------------------------------------------------------------
# Required JSON keys
# ---------------------------------------------------------------------------

REQUIRED_KEYS = {
    "original_time_complexity",
    "original_space_complexity",
    "bottleneck_explanation",
    "optimized_code",
    "new_time_complexity",
    "new_space_complexity",
    "optimization_summary",
}


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def analyze(java_code: str) -> dict:
    """
    Sends the Java code to Groq (Llama 3.3 70B) and returns parsed analysis.

    Args:
        java_code: Validated Java method string.

    Returns:
        A dict matching the required JSON schema.

    Raises:
        GroqError: If the API call fails.
        MalformedResponseError: If the response is not valid JSON or missing keys.
    """
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError(
            "GROQ_API_KEY environment variable is not set. "
            "Get a free key at https://console.groq.com and add it to your environment."
        )

    try:
        client = Groq(api_key=api_key)
        user_message = build_user_message(java_code)

        logger.info("Sending request to Groq (model: llama-3.3-70b-versatile)...")

        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user",   "content": user_message},
            ],
            temperature=0.1,
            max_tokens=2048,
        )

        raw_text = response.choices[0].message.content.strip()
        logger.info("Received raw response from Groq (%d chars).", len(raw_text))

    except RuntimeError:
        raise
    except Exception as exc:
        logger.exception("Groq API call failed: %s", exc)
        raise GroqError(f"Groq API call failed: {exc}") from exc

    # ── Parse JSON ────────────────────────────────────────────────────────
    # Strip markdown fencing defensively
    cleaned = raw_text
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()

    try:
        result = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        logger.error("Groq response was not valid JSON: %s", raw_text[:500])
        raise MalformedResponseError(
            f"Model returned non-JSON response: {exc}"
        ) from exc

    # ── Validate schema ───────────────────────────────────────────────────
    missing = REQUIRED_KEYS - result.keys()
    if missing:
        logger.error("Groq response missing keys: %s", missing)
        raise MalformedResponseError(
            f"Model response missing required fields: {missing}"
        )

    return result
