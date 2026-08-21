"""
lambda_function.py
------------------
AWS Lambda / Flask entry point for the Code Complexity Analyzer.

Routes:
    POST /analyze          — analyze code, save to history, return result
    GET  /history          — list 20 most recent analyses
    GET  /history/{id}     — retrieve a specific analysis by ID
    OPTIONS *              — CORS pre-flight
"""

import json
import logging
import sys
import os

# Ensure providers/ is importable when running as a Lambda package
sys.path.insert(0, os.path.dirname(__file__))

from history_client import generate_id, get_analysis, list_recent, save_analysis
from providers import get_provider
from providers.base import MalformedResponseError, ProviderError
from validator import ValidationError, validate_request

logger = logging.getLogger()
logger.setLevel(logging.INFO)


# ---------------------------------------------------------------------------
# HTTP helper
# ---------------------------------------------------------------------------

def _http_response(status_code: int, body: dict) -> dict:
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type":                 "application/json",
            "Access-Control-Allow-Origin":  "*",
            "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type, X-Api-Key",
        },
        "body": json.dumps(body, default=str),
    }


# ---------------------------------------------------------------------------
# Route handlers
# ---------------------------------------------------------------------------

def _handle_analyze(event: dict) -> dict:
    """POST /analyze"""
    try:
        raw_body = event.get("body") or "{}"
        body = json.loads(raw_body) if isinstance(raw_body, str) else raw_body
    except json.JSONDecodeError as exc:
        logger.warning("Malformed JSON body: %s", exc)
        return _http_response(400, {"error": "Request body is not valid JSON."})

    try:
        code, language = validate_request(body)
    except ValidationError as exc:
        logger.warning("Validation failed: %s", exc)
        return _http_response(exc.status_code, {"error": str(exc)})

    logger.info("Validated code (%d chars, language=%s). Calling provider.", len(code), language)

    provider = get_provider()
    try:
        result = provider.analyze(code, language)
    except MalformedResponseError as exc:
        logger.error("Provider returned malformed response: %s", exc)
        return _http_response(502, {"error": "The AI model returned an unexpected response format. Please try again."})
    except ProviderError as exc:
        logger.exception("Provider error: %s", exc)
        return _http_response(503, {"error": "AI service temporarily unavailable. Please try again."})
    except Exception as exc:
        logger.exception("Unexpected error during analysis: %s", exc)
        return _http_response(500, {"error": "An unexpected error occurred. Please try again."})

    # Save to history (non-fatal if it fails)
    analysis_id = generate_id()
    try:
        save_analysis(
            analysis_id=analysis_id,
            language=language,
            input_code=code,
            result=result,
            model=provider.name,
        )
    except Exception as exc:
        logger.error("History save failed (non-fatal): %s", exc)

    # Augment response with metadata
    result["analysis_id"] = analysis_id
    result["language"]    = language
    result["model"]       = provider.name

    logger.info("Analysis complete (id=%s). Returning 200.", analysis_id)
    return _http_response(200, result)


def _handle_get_history(_event: dict) -> dict:
    """GET /history"""
    try:
        items = list_recent(limit=20)
        return _http_response(200, {"analyses": items})
    except Exception as exc:
        logger.exception("Failed to list history: %s", exc)
        return _http_response(500, {"error": "Failed to retrieve history."})


def _handle_get_analysis(analysis_id: str) -> dict:
    """GET /history/{id}"""
    try:
        item = get_analysis(analysis_id)
        if item is None:
            return _http_response(404, {"error": f"Analysis '{analysis_id}' not found."})
        return _http_response(200, item)
    except Exception as exc:
        logger.exception("Failed to get analysis %s: %s", analysis_id, exc)
        return _http_response(500, {"error": "Failed to retrieve analysis."})


# ---------------------------------------------------------------------------
# Lambda / Flask entry point
# ---------------------------------------------------------------------------

def lambda_handler(event: dict, context) -> dict:
    """Route by HTTP method + path.

    Works in two environments:
      - AWS HTTP API Gateway: path parameters arrive in event['pathParameters']
        e.g. {'id': 'abc-123'} for the route /history/{id}
      - Local Flask dev server: parameters are embedded in event['path']
        e.g. '/history/abc-123'
    """
    method = (event.get("httpMethod") or event.get("requestContext", {}).get("http", {}).get("method") or "POST").upper()
    path   = (event.get("path") or event.get("rawPath") or "/analyze").rstrip("/") or "/analyze"

    logger.info("→ %s %s", method, path)

    if method == "OPTIONS":
        return _http_response(200, {})

    if method == "POST" and path == "/analyze":
        return _handle_analyze(event)

    if method == "GET" and path == "/history":
        return _handle_get_history(event)

    if method == "GET":
        # Try AWS pathParameters first (both 'id' and 'analysis_id' key names)
        path_params = event.get("pathParameters") or {}
        analysis_id = path_params.get("id") or path_params.get("analysis_id")

        # Fall back to extracting from raw path (local Flask dev server)
        if not analysis_id and path.startswith("/history/"):
            analysis_id = path[len("/history/"):].strip()

        if analysis_id:
            return _handle_get_analysis(analysis_id)

    return _http_response(404, {"error": f"No route for {method} {path}"})
