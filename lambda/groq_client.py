import json
import logging
import os
import html

from groq import Groq

from prompt_builder import build_user_message, get_system_prompt

logger = logging.getLogger(__name__)

# Default to the largest available model; override via GROQ_MODEL env var.
# Check current available models at: https://console.groq.com/docs/models
MODEL_NAME = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")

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
# Exceptions
# ---------------------------------------------------------------------------

class GroqError(Exception):
    """Raised when the Groq API call fails for any reason."""


class MalformedResponseError(GroqError):
    """Raised when the model returns text that is not valid JSON."""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _unescape_result(result: dict) -> dict:
    """
    Unescape HTML entities in every string value of the result dict.

    Groq (and other LLMs) occasionally HTML-escape characters inside JSON
    string values — e.g. 'HashSet&lt;Integer&gt;' instead of 'HashSet<Integer>'.
    This pass fixes that before the data is returned or stored.
    """
    return {
        k: html.unescape(v) if isinstance(v, str) else v
        for k, v in result.items()
    }


def _strip_markdown_fence(text: str) -> str:
    """Remove ```json ... ``` or ``` ... ``` fencing that the model may add."""
    stripped = text.strip()
    if not stripped.startswith("```"):
        return stripped
    lines = stripped.splitlines()
    # Remove opening fence line (e.g. ```json or ```)
    lines = lines[1:]
    # Remove closing fence line
    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]
    return "\n".join(lines).strip()


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def analyze(code: str, language: str = "java") -> dict:
    """
    Send code to Groq (Llama 3.3 70B) and return the parsed analysis dict.

    Args:
        code:     Validated source code string.
        language: Language key — 'java', 'python', 'javascript', or 'cpp'.

    Returns:
        Dict matching the required JSON schema with all HTML entities unescaped.

    Raises:
        GroqError:              If the API call fails.
        MalformedResponseError: If the response is not valid JSON or missing keys.
    """
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise GroqError(
            "GROQ_API_KEY environment variable is not set. "
            "Get a free key at https://console.groq.com and add it to your .env file."
        )

    system_prompt = get_system_prompt(language)
    user_message  = build_user_message(code, language)

    try:
        client = Groq(api_key=api_key)
        logger.info("Sending request to Groq (model=%s, language=%s)…", MODEL_NAME, language)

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
        logger.info("Received raw response from Groq (%d chars).", len(raw_text))

    except GroqError:
        raise
    except Exception as exc:
        logger.exception("Groq API call failed: %s", exc)
        raise GroqError(f"Groq API call failed: {exc}") from exc

    # ── Parse JSON ────────────────────────────────────────────────────────
    cleaned = _strip_markdown_fence(raw_text)

    try:
        result = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        logger.error("Groq response was not valid JSON: %.500s", raw_text)
        raise MalformedResponseError(f"Model returned non-JSON response: {exc}") from exc

    missing = REQUIRED_KEYS - result.keys()
    if missing:
        logger.error("Groq response missing keys: %s", missing)
        raise MalformedResponseError(f"Model response missing required fields: {missing}")

    # ── Sanitize HTML entities ─────────────────────────────────────────────
    # LLMs occasionally escape < > & inside string values; fix before returning.
    return _unescape_result(result)

