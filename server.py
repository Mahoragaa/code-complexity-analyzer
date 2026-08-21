"""
server.py
---------
Local development server.
Serves the frontend at / and proxies all API routes through the Lambda handler.

Usage (from project root):
    python server.py   →  http://localhost:5000
"""

import json
import logging
import os
import sys

# ── Load .env ────────────────────────────────────────────────────────────────
_env_path = os.path.join(os.path.dirname(__file__), ".env")
if os.path.exists(_env_path):
    with open(_env_path) as _f:
        for _line in _f:
            _line = _line.strip()
            if _line and "=" in _line and not _line.startswith("#"):
                _k, _v = _line.split("=", 1)
                os.environ.setdefault(_k.strip(), _v.strip())

# ── Make lambda/ importable ───────────────────────────────────────────────────
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "lambda"))

from flask import Flask, jsonify, request, send_from_directory
from lambda_function import lambda_handler

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__, static_folder="frontend")


# ── Frontend ──────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return send_from_directory("frontend", "index.html")


# ── Generic Lambda proxy helper ───────────────────────────────────────────────

def _proxy(method: str, path: str, body: str = "") -> tuple:
    event = {
        "httpMethod":            method,
        "path":                  path,
        "headers":               dict(request.headers),
        "body":                  body or request.get_data(as_text=True),
        "queryStringParameters": request.args.to_dict(),
    }
    lam_resp    = lambda_handler(event, None)
    status_code = lam_resp.get("statusCode", 500)
    body_obj    = json.loads(lam_resp.get("body", "{}"))
    resp        = jsonify(body_obj)
    resp.status_code = status_code
    resp.headers["Access-Control-Allow-Origin"] = "*"
    return resp


# ── Routes ────────────────────────────────────────────────────────────────────

@app.route("/analyze", methods=["POST", "OPTIONS"])
def analyze():
    if request.method == "OPTIONS":
        r = app.make_default_options_response()
        r.headers.update({
            "Access-Control-Allow-Origin":  "*",
            "Access-Control-Allow-Methods": "POST, OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type",
        })
        return r
    return _proxy("POST", "/analyze")


@app.route("/history", methods=["GET"])
def history_list():
    return _proxy("GET", "/history")


@app.route("/history/<analysis_id>", methods=["GET"])
def history_item(analysis_id: str):
    return _proxy("GET", f"/history/{analysis_id}")


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("\n" + "=" * 58)
    print("  Code Complexity Analyzer — Local Dev Server")
    print("  http://localhost:5000")
    print("=" * 58 + "\n")
    app.run(host="0.0.0.0", port=5000, debug=True)
