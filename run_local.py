"""
run_local.py
------------
A simple local runner that simulates API Gateway events and invokes
the Lambda handler directly — no AWS account needed.

Usage (run from the project root):
    python run_local.py
    python run_local.py --code "public int sum(int a, int b) { return a + b; }"
    python run_local.py --code "def find_dups(lst): ..." --language python

Run from:  C:\\Users\\arora\\Desktop\\ai\\complexity-analyzer\\
"""

import json
import sys
import os
import argparse

# ── Load .env file automatically ──────────────────────────────────────────────
_env_path = os.path.join(os.path.dirname(__file__), ".env")
if os.path.exists(_env_path):
    with open(_env_path) as _f:
        for _line in _f:
            _line = _line.strip()
            if _line and "=" in _line and not _line.startswith("#"):
                _k, _v = _line.split("=", 1)
                os.environ.setdefault(_k.strip(), _v.strip())

# Ensure the lambda/ directory is on the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "lambda"))

from lambda_function import lambda_handler  # type: ignore[import-not-found]


def simulate(code: str, language: str = "java") -> None:
    """Build a fake API Gateway event and invoke the handler."""

    # This matches the shape the frontend sends (and API Gateway proxies)
    event = {
        "httpMethod": "POST",
        "path": "/analyze",
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps({"code": code, "language": language}),
    }

    print("\n" + "=" * 60)
    print(f"  LOCAL LAMBDA INVOCATION  [{language.upper()}]")
    print("=" * 60)
    print(f"  Input code ({len(code)} chars):\n  {code[:80]}{'...' if len(code) > 80 else ''}")

    response = lambda_handler(event, None)
    body = json.loads(response["body"])

    print(f"\n  HTTP Status : {response['statusCode']}")
    print("-" * 60)
    print(json.dumps(body, indent=2, ensure_ascii=False))
    print("=" * 60 + "\n")


def simulate_error(label: str, bad_body) -> None:
    """Simulate an error scenario."""
    event = {
        "httpMethod": "POST",
        "path": "/analyze",
        "body": json.dumps(bad_body) if isinstance(bad_body, dict) else bad_body,
    }
    response = lambda_handler(event, None)
    body = json.loads(response["body"])
    print(f"  [{label}] -> HTTP {response['statusCode']}  |  {body.get('error', '')}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Local Lambda test runner")
    parser.add_argument(
        "--code",
        type=str,
        default="public int findMax(int[] arr) { int max = arr[0]; for (int i = 1; i < arr.length; i++) { if (arr[i] > max) max = arr[i]; } return max; }",
        help="Source code string to analyse",
    )
    parser.add_argument(
        "--language",
        type=str,
        default="java",
        choices=["java", "python", "javascript", "cpp"],
        help="Language of the submitted code (default: java)",
    )
    args = parser.parse_args()

    # ── Happy path ──────────────────────────────────────────────────────────
    simulate(args.code, args.language)

    # ── Error scenarios ─────────────────────────────────────────────────────
    print("Error scenario tests:")
    print("-" * 60)
    simulate_error("Missing field",    {"wrong_key": "code"})
    simulate_error("Empty string",     {"code": "   ", "language": "java"})
    simulate_error("Too long",         {"code": "x" * 4_001, "language": "java"})
    simulate_error("Bad language",     {"code": "int x = 1;", "language": "cobol"})
    simulate_error("Malformed JSON",   "this is not json {{{")
    simulate_error("Null body",        None)
    print()
