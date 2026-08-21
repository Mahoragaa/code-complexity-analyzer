"""
lambda_function.py
------------------
Entry point for the AWS Lambda function.

Phase 2 — Skeleton / Mock version.
The Bedrock integration will be wired in Phase 4 by replacing
_mock_analysis_response() with a real call to bedrock_client.invoke().
"""

import json
import logging

from groq_client import GroqError, MalformedResponseError, analyze
from validator import ValidationError, validate_request

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# ---------------------------------------------------------------------------
# HTTP helper
# ---------------------------------------------------------------------------

def _http_response(status_code: int, body: dict) -> dict:
    """Wraps a dict into the API Gateway Lambda Proxy response format."""
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",          # CORS — tighten in production
            "Access-Control-Allow-Methods": "POST, OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type, X-Api-Key",
        },
        "body": json.dumps(body),
    }


# Phase 2 mock removed — replaced by real Gemini call in Phase 4.


# ---------------------------------------------------------------------------
# Handler
# ---------------------------------------------------------------------------

def lambda_handler(event: dict, context) -> dict:
    """
    AWS Lambda entry point.

    Expected request:
        POST /analyze
        Content-Type: application/json
        Body: { "java_code": "<raw Java method string>" }

    Returns:
        200 + structured JSON analysis on success.
        400 on validation error.
        500 on unexpected server error.
    """
    logger.info("Received event: %s", json.dumps(event))

    # ── 1. Parse body ──────────────────────────────────────────────────────
    try:
        raw_body = event.get("body") or "{}"
        # API Gateway sends the body as a string when using Lambda Proxy Integration
        body = json.loads(raw_body) if isinstance(raw_body, str) else raw_body
    except json.JSONDecodeError as exc:
        logger.warning("Malformed JSON body: %s", exc)
        return _http_response(400, {"error": "Request body is not valid JSON."})

    # ── 2. Validate ────────────────────────────────────────────────────────
    try:
        java_code = validate_request(body)
    except ValidationError as exc:
        logger.warning("Validation failed: %s", exc)
        return _http_response(exc.status_code, {"error": str(exc)})

    logger.info("Validated java_code (%d chars). Calling analysis.", len(java_code))

    # ── 3. Analyse (real Gemini call) ───────────────────────────────────────
    try:
        result = analyze(java_code)
    except MalformedResponseError as exc:
        logger.error("Model returned malformed response: %s", exc)
        return _http_response(502, {"error": "The AI model returned an unexpected response format. Please try again."})
    except GroqError as exc:
        logger.error("Groq API error: %s", exc)
        return _http_response(503, {"error": "AI service temporarily unavailable. Please try again."})
    except Exception as exc:  # noqa: BLE001
        logger.exception("Unexpected error during analysis: %s", exc)
        return _http_response(500, {"error": "Internal server error. Please try again."})

    # ── 4. Return ──────────────────────────────────────────────────────────
    logger.info("Analysis complete. Returning 200.")
    return _http_response(200, result)
