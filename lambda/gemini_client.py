"""
gemini_client.py
----------------
Handles all communication with the Google Gemini API.
Uses the newer `google-genai` SDK (google-genai package).

Default model : gemini-3.1-pro-preview  (requires Gemini Pro / Google One AI Premium)
Override      : set GEMINI_MODEL env var to any model you have access to.
                e.g. GEMINI_MODEL=gemini-2.0-flash-lite  (free tier fallback)
"""

import html
import json
import logging
import os

from prompt_builder import build_user_message, get_system_prompt

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------

class GeminiError(Exception):
    """Raised when the Gemini API call fails for any reason."""


class MalformedResponseError(GeminiError):
    """Raised when Gemini returns text that is not valid JSON."""


# ---------------------------------------------------------------------------
# Required JSON keys
# ---------------------------------------------------------------------------

REQUIRED_KEYS = frozenset({
    "original_time_complexity",
    "original_space_complexity",
    "bottleneck_explanation",
    "optimized_code",
    "new_time_complexity",
    "new_space_complexity",
    "optimization_summary",
})


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _unescape_result(result: dict) -> dict:
    """Unescape HTML entities in string values (LLMs sometimes escape < > &)."""
    return {k: html.unescape(v) if isinstance(v, str) else v for k, v in result.items()}


def _strip_fence(text: str) -> str:
    """Remove ```json ... ``` or ``` ... ``` fencing the model may add."""
    s = text.strip()
    if not s.startswith("```"):
        return s
    lines = s.splitlines()[1:]          # drop opening fence line
    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]              # drop closing fence line
    return "\n".join(lines).strip()


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def analyze(code: str, language: str = "java") -> dict:
    """
    Sends code to Gemini and returns the parsed analysis dict.

    Args:
        code:     Validated source code string.
        language: Language key — 'java', 'python', 'javascript', or 'cpp'.

    Returns:
        Dict matching the required JSON schema with HTML entities unescaped.

    Raises:
        GeminiError:           If the API call fails or the key is missing.
        MalformedResponseError: If the response is not valid JSON or missing keys.
    """
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise GeminiError(
            "GEMINI_API_KEY environment variable is not set. "
            "Add it to your .env file or Lambda environment variables. "
            "Get a free key at https://aistudio.google.com/apikey"
        )

    system_prompt = get_system_prompt(language)
    user_message  = build_user_message(code, language)

    try:
        from google import genai            # type: ignore  (optional dependency)
        from google.genai import types      # type: ignore

        model = os.environ.get("GEMINI_MODEL", "gemini-3.1-pro-preview")
        client = genai.Client(api_key=api_key)
        logger.info("Sending request to Gemini (model=%s, language=%s)...", model, language)

        response = client.models.generate_content(
            model=model,
            contents=user_message,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.1,
                max_output_tokens=2048,
            ),
        )

        raw_text = response.text.strip()
        logger.info("Received raw response from Gemini (%d chars).", len(raw_text))

    except GeminiError:
        raise
    except ImportError:
        raise GeminiError(
            "google-genai package is not installed. "
            "Run: pip install google-genai"
        )
    except Exception as exc:
        logger.exception("Gemini API call failed: %s", exc)
        raise GeminiError(f"Gemini API call failed: {exc}") from exc

    # ── Parse JSON ────────────────────────────────────────────────────────
    cleaned = _strip_fence(raw_text)

    try:
        result = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        logger.error("Gemini response was not valid JSON: %s", raw_text[:500])
        raise MalformedResponseError(f"Model returned non-JSON response: {exc}") from exc

    # ── Validate schema ───────────────────────────────────────────────────
    missing = REQUIRED_KEYS - result.keys()
    if missing:
        logger.error("Gemini response missing keys: %s", missing)
        raise MalformedResponseError(f"Model response missing required fields: {missing}")

    # ── Sanitize HTML entities ─────────────────────────────────────────────
    return _unescape_result(result)
