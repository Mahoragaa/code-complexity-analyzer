"""
openai_client.py
----------------
Handles all communication with the OpenAI API.
Uses the openai>=1.0.0 SDK (openai package).

Model used: gpt-4o-mini  (cheap, fast, excellent at code tasks)
"""

import html
import json
import logging
import os

from prompt_builder import build_user_message, get_system_prompt

logger = logging.getLogger(__name__)

MODEL_NAME = "gpt-4o-mini"


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------

class OpenAIError(Exception):
    """Raised when the OpenAI API call fails for any reason."""


class MalformedResponseError(OpenAIError):
    """Raised when OpenAI returns text that is not valid JSON."""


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
    Send code to OpenAI (gpt-4o-mini) and return the parsed analysis dict.

    Args:
        code:     Validated source code string.
        language: Language key -- 'java', 'python', 'javascript', or 'cpp'.

    Returns:
        Dict matching the required JSON schema with HTML entities unescaped.

    Raises:
        OpenAIError:           If the API call fails or the key is missing.
        MalformedResponseError: If the response is not valid JSON or missing keys.
    """
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise OpenAIError(
            "OPENAI_API_KEY environment variable is not set. "
            "Add it to your .env file or Lambda environment variables. "
            "Get a key at https://platform.openai.com/api-keys"
        )

    system_prompt = get_system_prompt(language)
    user_message  = build_user_message(code, language)

    try:
        from openai import OpenAI  # type: ignore  (optional dependency)

        client = OpenAI(api_key=api_key)
        logger.info("Sending request to OpenAI (model=%s, language=%s)...", MODEL_NAME, language)

        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user",   "content": user_message},
            ],
            temperature=0.1,
            max_tokens=2048,
        )

        raw_text = response.choices[0].message.content.strip()
        logger.info("Received raw response from OpenAI (%d chars).", len(raw_text))

    except OpenAIError:
        raise
    except ImportError:
        raise OpenAIError(
            "openai package is not installed. "
            "Run: pip install openai"
        )
    except Exception as exc:
        logger.exception("OpenAI API call failed: %s", exc)
        raise OpenAIError(f"OpenAI API call failed: {exc}") from exc

    # -- Parse JSON ------------------------------------------------------------
    cleaned = _strip_fence(raw_text)

    try:
        result = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        logger.error("OpenAI response was not valid JSON: %s", raw_text[:500])
        raise MalformedResponseError(f"Model returned non-JSON response: {exc}") from exc

    # -- Validate schema -------------------------------------------------------
    missing = REQUIRED_KEYS - result.keys()
    if missing:
        logger.error("OpenAI response missing keys: %s", missing)
        raise MalformedResponseError(f"Model response missing required fields: {missing}")

    # -- Sanitize HTML entities ------------------------------------------------
    return _unescape_result(result)
