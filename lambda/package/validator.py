"""
validator.py
------------
Validates the incoming request payload before any LLM call is made.
Keeping validation in its own module makes it independently unit-testable
and keeps lambda_function.py clean.
"""

MAX_CODE_LENGTH = 4_000  # characters — keeps Bedrock token spend bounded


class ValidationError(Exception):
    """Raised when the request payload fails validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.status_code = status_code


def validate_request(body: dict) -> str:
    """
    Validates the parsed request body and returns the sanitised java_code string.

    Args:
        body: Parsed JSON dict from the API Gateway request body.

    Returns:
        The trimmed java_code string, ready to be forwarded to the LLM.

    Raises:
        ValidationError: If any validation rule is violated.
    """
    if not isinstance(body, dict):
        raise ValidationError("Request body must be a JSON object.")

    if "java_code" not in body:
        raise ValidationError(
            "Missing required field: 'java_code'. "
            "Send a JSON body like: {\"java_code\": \"public int example() {...}\"}"
        )

    java_code = body["java_code"]

    if not isinstance(java_code, str):
        raise ValidationError("Field 'java_code' must be a string.")

    java_code = java_code.strip()

    if not java_code:
        raise ValidationError("Field 'java_code' must not be empty.")

    if len(java_code) > MAX_CODE_LENGTH:
        raise ValidationError(
            f"Field 'java_code' exceeds the maximum allowed length of "
            f"{MAX_CODE_LENGTH} characters (received {len(java_code)})."
        )

    return java_code
