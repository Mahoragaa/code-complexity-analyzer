"""
test_handler.py
---------------
pytest unit tests for the Code Complexity Analyzer Lambda handler.

Run from project root:
    pip install pytest
    pytest lambda/test_handler.py -v

Each test exercises a specific input scenario to verify the validation layer,
routing, and response format are correct BEFORE deploying to AWS.
"""

import json
import sys
import os
from unittest.mock import patch, MagicMock

# Make lambda/ importable when running tests from the project root
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

import pytest
from lambda_function import lambda_handler
from providers.base import MalformedResponseError, ProviderError


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _event(body, method: str = "POST", path: str = "/analyze") -> dict:
    """Mimics the API Gateway Lambda Proxy Integration event shape."""
    return {
        "httpMethod": method,
        "path":       path,
        "headers":    {"Content-Type": "application/json"},
        "body":       json.dumps(body) if isinstance(body, dict) else body,
    }


def _body(response: dict) -> dict:
    return json.loads(response["body"])


# Reusable mock — matches the exact schema the provider must return
MOCK_ANALYSIS = {
    "original_time_complexity":  "O(1)",
    "original_space_complexity": "O(1)",
    "bottleneck_explanation":    "No bottleneck — simple addition.",
    "optimized_code":            "public int sum(int a, int b) { return a + b; }",
    "new_time_complexity":       "O(1)",
    "new_space_complexity":      "O(1)",
    "optimization_summary":      "Already optimal.",
}

# Patch target: lambda_function imports get_provider, which returns an object
# whose .analyze() is called. We patch at the provider level.
MOCK_PROVIDER_PATH = "lambda_function.get_provider"


def _make_provider_mock():
    mock_provider = MagicMock()
    mock_provider.analyze.return_value = MOCK_ANALYSIS
    mock_provider.name = "mock-provider"
    return mock_provider


def _make_provider_mock_malformed():
    mock_provider = MagicMock()
    mock_provider.analyze.side_effect = MalformedResponseError("bad json")
    mock_provider.name = "mock-provider"
    return mock_provider


def _make_provider_mock_error():
    mock_provider = MagicMock()
    mock_provider.analyze.side_effect = ProviderError("api down")
    mock_provider.name = "mock-provider"
    return mock_provider


# ---------------------------------------------------------------------------
# Happy-path tests
# ---------------------------------------------------------------------------

class TestHappyPath:

    def test_valid_java_code_returns_200(self):
        with patch(MOCK_PROVIDER_PATH, return_value=_make_provider_mock()):
            event = _event({"code": "public int sum(int a, int b) { return a + b; }", "language": "java"})
            assert lambda_handler(event, None)["statusCode"] == 200

    def test_legacy_java_code_field_still_works(self):
        """Backward-compat: old 'java_code' field must still be accepted."""
        with patch(MOCK_PROVIDER_PATH, return_value=_make_provider_mock()):
            event = _event({"java_code": "public int sum(int a, int b) { return a + b; }"})
            assert lambda_handler(event, None)["statusCode"] == 200

    def test_response_contains_all_required_fields(self):
        with patch(MOCK_PROVIDER_PATH, return_value=_make_provider_mock()):
            event = _event({"code": "public int sum(int a, int b) { return a + b; }", "language": "java"})
            body = _body(lambda_handler(event, None))
            for key in MOCK_ANALYSIS:
                assert key in body, f"Missing key in response: {key}"

    def test_response_body_is_valid_json(self):
        with patch(MOCK_PROVIDER_PATH, return_value=_make_provider_mock()):
            event = _event({"code": "public void foo() {}", "language": "java"})
            assert isinstance(_body(lambda_handler(event, None)), dict)

    def test_cors_header_present(self):
        with patch(MOCK_PROVIDER_PATH, return_value=_make_provider_mock()):
            event = _event({"code": "public void foo() {}", "language": "java"})
            resp = lambda_handler(event, None)
            assert resp["headers"]["Access-Control-Allow-Origin"] == "*"

    def test_content_type_header_is_json(self):
        with patch(MOCK_PROVIDER_PATH, return_value=_make_provider_mock()):
            event = _event({"code": "public void foo() {}", "language": "java"})
            resp = lambda_handler(event, None)
            assert resp["headers"]["Content-Type"] == "application/json"

    def test_python_language_accepted(self):
        with patch(MOCK_PROVIDER_PATH, return_value=_make_provider_mock()):
            event = _event({"code": "def f(): pass", "language": "python"})
            assert lambda_handler(event, None)["statusCode"] == 200

    def test_javascript_language_accepted(self):
        with patch(MOCK_PROVIDER_PATH, return_value=_make_provider_mock()):
            event = _event({"code": "function f() {}", "language": "javascript"})
            assert lambda_handler(event, None)["statusCode"] == 200

    def test_cpp_language_accepted(self):
        with patch(MOCK_PROVIDER_PATH, return_value=_make_provider_mock()):
            event = _event({"code": "int f() { return 0; }", "language": "cpp"})
            assert lambda_handler(event, None)["statusCode"] == 200

    def test_options_preflight_returns_200(self):
        event = {"httpMethod": "OPTIONS", "path": "/analyze", "body": None}
        assert lambda_handler(event, None)["statusCode"] == 200

    def test_response_includes_analysis_id(self):
        with patch(MOCK_PROVIDER_PATH, return_value=_make_provider_mock()):
            event = _event({"code": "public void foo() {}", "language": "java"})
            body = _body(lambda_handler(event, None))
            assert "analysis_id" in body

    def test_response_includes_language(self):
        with patch(MOCK_PROVIDER_PATH, return_value=_make_provider_mock()):
            event = _event({"code": "public void foo() {}", "language": "java"})
            body = _body(lambda_handler(event, None))
            assert body.get("language") == "java"


# ---------------------------------------------------------------------------
# Validation error tests
# ---------------------------------------------------------------------------

class TestValidationErrors:

    def test_missing_code_field_returns_400(self):
        event = _event({"wrong_key": "some code"})
        resp = lambda_handler(event, None)
        assert resp["statusCode"] == 400
        # Error message must mention 'code' (the correct field name)
        assert "code" in _body(resp)["error"]

    def test_empty_code_returns_400(self):
        event = _event({"code": "   ", "language": "java"})
        assert lambda_handler(event, None)["statusCode"] == 400

    def test_code_exceeds_max_length_returns_400(self):
        event = _event({"code": "x" * 4_001, "language": "java"})
        resp = lambda_handler(event, None)
        assert resp["statusCode"] == 400
        assert "4000" in _body(resp)["error"]

    def test_code_at_exact_max_length_returns_200(self):
        with patch(MOCK_PROVIDER_PATH, return_value=_make_provider_mock()):
            event = _event({"code": "x" * 4_000, "language": "java"})
            assert lambda_handler(event, None)["statusCode"] == 200

    def test_non_string_code_returns_400(self):
        event = _event({"code": 12345, "language": "java"})
        assert lambda_handler(event, None)["statusCode"] == 400

    def test_unsupported_language_returns_400(self):
        event = _event({"code": "int x = 1;", "language": "cobol"})
        resp = lambda_handler(event, None)
        assert resp["statusCode"] == 400
        assert "cobol" in _body(resp)["error"].lower()

    def test_empty_body_returns_400(self):
        assert lambda_handler(_event({}), None)["statusCode"] == 400

    def test_null_body_is_handled(self):
        event = {"httpMethod": "POST", "path": "/analyze", "body": None}
        assert lambda_handler(event, None)["statusCode"] == 400

    def test_malformed_json_body_returns_400(self):
        event = {"httpMethod": "POST", "path": "/analyze", "body": "this is not json {{{"}
        resp = lambda_handler(event, None)
        assert resp["statusCode"] == 400
        assert "JSON" in _body(resp)["error"]

    def test_non_object_json_body_returns_400(self):
        """A JSON array or string at the top level is not a valid request."""
        event = {"httpMethod": "POST", "path": "/analyze", "body": '["list", "not", "object"]'}
        assert lambda_handler(event, None)["statusCode"] == 400

    def test_language_field_is_case_insensitive(self):
        """JAVA / Java / java should all be accepted."""
        with patch(MOCK_PROVIDER_PATH, return_value=_make_provider_mock()):
            event = _event({"code": "public void foo() {}", "language": "JAVA"})
            assert lambda_handler(event, None)["statusCode"] == 200


# ---------------------------------------------------------------------------
# Routing tests
# ---------------------------------------------------------------------------

class TestRouting:

    def test_unknown_route_returns_404(self):
        event = {"httpMethod": "GET", "path": "/nonexistent", "body": None}
        assert lambda_handler(event, None)["statusCode"] == 404

    def test_get_history_returns_200(self):
        event = {"httpMethod": "GET", "path": "/history", "body": None}
        resp = lambda_handler(event, None)
        assert resp["statusCode"] == 200
        assert "analyses" in _body(resp)

    def test_get_history_item_via_path_returns_404_for_unknown_id(self):
        """Should return 404 (not crash) when the ID doesn't exist in SQLite."""
        event = {
            "httpMethod": "GET",
            "path":       "/history/nonexistent-id-12345",
            "body":       None,
        }
        assert lambda_handler(event, None)["statusCode"] == 404

    def test_get_history_item_via_pathParameters_returns_404_for_unknown_id(self):
        """AWS HTTP API passes path params in pathParameters, not in path."""
        event = {
            "httpMethod":      "GET",
            "path":            "/history/{id}",
            "pathParameters":  {"id": "nonexistent-id-12345"},
            "body":            None,
        }
        assert lambda_handler(event, None)["statusCode"] == 404

    def test_pathParameters_analysis_id_key_also_accepted(self):
        """Both 'id' and 'analysis_id' keys in pathParameters must be handled."""
        event = {
            "httpMethod":      "GET",
            "path":            "/history/{analysis_id}",
            "pathParameters":  {"analysis_id": "nonexistent-id-99999"},
            "body":            None,
        }
        assert lambda_handler(event, None)["statusCode"] == 404


# ---------------------------------------------------------------------------
# Provider error tests
# ---------------------------------------------------------------------------

class TestProviderErrors:

    def test_malformed_provider_response_returns_502(self):
        """MalformedResponseError from any provider should yield HTTP 502."""
        with patch(MOCK_PROVIDER_PATH, return_value=_make_provider_mock_malformed()):
            event = _event({"code": "public void foo() {}", "language": "java"})
            resp = lambda_handler(event, None)
            assert resp["statusCode"] == 502
            assert "unexpected response" in _body(resp)["error"].lower()

    def test_provider_error_returns_503(self):
        """ProviderError (API down, network error, etc.) should yield HTTP 503."""
        with patch(MOCK_PROVIDER_PATH, return_value=_make_provider_mock_error()):
            event = _event({"code": "public void foo() {}", "language": "java"})
            resp = lambda_handler(event, None)
            assert resp["statusCode"] == 503
            assert "unavailable" in _body(resp)["error"].lower()
