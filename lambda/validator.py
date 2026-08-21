"""
validator.py
------------
Validates the incoming request payload before any LLM call is made.
Accepts both the old 'java_code' field (backward-compat) and the new 'code' + 'language' fields.
"""

MAX_CODE_LENGTH = 4_000  # characters — keeps token spend bounded

SUPPORTED_LANGUAGES: frozenset[str] = frozenset({"java", "python", "javascript", "cpp"})
DEFAULT_LANGUAGE = "java"


class ValidationError(Exception):
    """Raised when the request payload fails validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.status_code = status_code


def validate_request(body: dict) -> tuple[str, str]:
    """
    Validates the parsed request body.

    Supports two calling conventions:
      Legacy : { "java_code": "..." }
      Current: { "code": "...", "language": "java" }

    Returns:
        Tuple of (code: str, language: str)

    Raises:
        ValidationError: If any validation rule is violated.
    """
    if not isinstance(body, dict):
        raise ValidationError("Request body must be a JSON object.")

    # ── code field ─────────────────────────────────────────────────────────
    code = body.get("code") or body.get("java_code")
    if code is None:
        raise ValidationError(
            "Missing required field: 'code'. "
            'Send a JSON body like: {"code": "...", "language": "java"}'
        )

    if not isinstance(code, str):
        raise ValidationError("Field 'code' must be a string.")

    code = code.strip()

    if not code:
        raise ValidationError("Field 'code' must not be empty.")

    if len(code) > MAX_CODE_LENGTH:
        raise ValidationError(
            f"Field 'code' exceeds the maximum allowed length of "
            f"{MAX_CODE_LENGTH} characters (received {len(code)})."
        )

    # ── language field ─────────────────────────────────────────────────────
    language = body.get("language", DEFAULT_LANGUAGE)

    if not isinstance(language, str):
        raise ValidationError("Field 'language' must be a string.")

    language = language.strip().lower()

    if language not in SUPPORTED_LANGUAGES:
        raise ValidationError(
            f"Unsupported language '{language}'. "
            f"Supported: {', '.join(sorted(SUPPORTED_LANGUAGES))}"
        )

    return code, language
