"""
history_client.py
-----------------
Persistent storage for analysis history.

Storage backend selection (automatic):
  DynamoDB — used when HISTORY_TABLE env var is set (AWS production).
  SQLite   — fallback for local development (no config needed).

DynamoDB schema:
  PK  : analysis_id  (String)
  GSI : entity_type (PK) + created_at (SK)  → EntityTypeCreatedAtIndex
        Allows time-ordered queries of all ANALYSIS records.
"""

import json
import logging
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# DynamoDB helpers
# ---------------------------------------------------------------------------

def _get_table():
    """Return a boto3 DynamoDB Table, or None if unavailable."""
    table_name = os.environ.get("HISTORY_TABLE")
    if not table_name:
        return None
    try:
        import boto3  # type: ignore
        return boto3.resource("dynamodb").Table(table_name)
    except Exception as exc:
        logger.warning("DynamoDB unavailable (%s) — using SQLite fallback.", exc)
        return None


# ---------------------------------------------------------------------------
# SQLite helpers
# ---------------------------------------------------------------------------

def _db_path() -> Path:
    # Lambda /tmp is writable but ephemeral; locally use project root.
    base = os.environ.get("SQLITE_DIR", "")
    root = Path(base) if base else Path(__file__).parent.parent
    return root / "history.db"


def _get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(_db_path()))
    conn.row_factory = sqlite3.Row
    _init_schema(conn)
    return conn


def _init_schema(conn: sqlite3.Connection) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS analyses (
            analysis_id  TEXT PRIMARY KEY,
            language     TEXT NOT NULL,
            input_code   TEXT NOT NULL,
            result       TEXT NOT NULL,
            model        TEXT NOT NULL DEFAULT '',
            created_at   TEXT NOT NULL
        )
    """)
    conn.commit()


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def generate_id() -> str:
    """Generate a unique analysis ID."""
    return str(uuid.uuid4())


def save_analysis(
    analysis_id: str,
    language: str,
    input_code: str,
    result: dict,
    model: str = "",
) -> None:
    """Persist an analysis result to DynamoDB (prod) or SQLite (local)."""
    created_at = datetime.now(timezone.utc).isoformat()

    table = _get_table()
    if table is not None:
        try:
            table.put_item(Item={
                "analysis_id":  analysis_id,
                "entity_type":  "ANALYSIS",      # GSI partition key
                "language":     language,
                "input_code":   input_code,
                "result":       result,           # DynamoDB stores maps natively
                "model":        model,
                "created_at":   created_at,
            })
            logger.info("Saved analysis %s to DynamoDB.", analysis_id)
            return
        except Exception as exc:
            logger.error("DynamoDB save failed (%s) — falling back to SQLite.", exc)

    # SQLite fallback
    try:
        with _get_conn() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO analyses VALUES (?,?,?,?,?,?)",
                (analysis_id, language, input_code, json.dumps(result), model, created_at),
            )
        logger.info("Saved analysis %s to SQLite.", analysis_id)
    except Exception as exc:
        logger.error("SQLite save also failed: %s — analysis not persisted.", exc)


def list_recent(limit: int = 20) -> list:
    """Return the most recent analyses, newest first."""
    table = _get_table()

    if table is not None:
        try:
            from boto3.dynamodb.conditions import Key  # type: ignore
            resp = table.query(
                IndexName="EntityTypeCreatedAtIndex",
                KeyConditionExpression=Key("entity_type").eq("ANALYSIS"),
                ScanIndexForward=False,
                Limit=limit,
            )
            return [_dynamo_summary(item) for item in resp.get("Items", [])]
        except Exception as exc:
            logger.error("DynamoDB list failed (%s) — falling back to SQLite.", exc)

    try:
        with _get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM analyses ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [_sqlite_summary(row) for row in rows]
    except Exception as exc:
        logger.error("SQLite list failed: %s", exc)
        return []


def get_analysis(analysis_id: str) -> Optional[dict]:
    """Return a full analysis record by ID, or None if not found."""
    table = _get_table()

    if table is not None:
        try:
            resp = table.get_item(Key={"analysis_id": analysis_id})
            item = resp.get("Item")
            if item:
                return _dynamo_full(item)
        except Exception as exc:
            logger.error("DynamoDB get failed (%s) — falling back to SQLite.", exc)

    try:
        with _get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM analyses WHERE analysis_id = ?", (analysis_id,)
            ).fetchone()
        if row:
            return _sqlite_full(row)
    except Exception as exc:
        logger.error("SQLite get failed: %s", exc)

    return None


# ---------------------------------------------------------------------------
# Serialization helpers
# ---------------------------------------------------------------------------

def _dynamo_summary(item: dict) -> dict:
    r = item.get("result", {})
    return {
        "analysis_id":              item["analysis_id"],
        "language":                 item.get("language", "java"),
        "code_preview":             item.get("input_code", "")[:120],
        "model":                    item.get("model", ""),
        "created_at":               item.get("created_at", ""),
        "original_time_complexity": r.get("original_time_complexity", ""),
        "new_time_complexity":      r.get("new_time_complexity", ""),
    }


def _dynamo_full(item: dict) -> dict:
    return {
        "analysis_id": item["analysis_id"],
        "language":    item.get("language", "java"),
        "input_code":  item.get("input_code", ""),
        "model":       item.get("model", ""),
        "created_at":  item.get("created_at", ""),
        "result":      item.get("result", {}),
    }


def _sqlite_summary(row) -> dict:
    r = json.loads(row["result"])
    return {
        "analysis_id":              row["analysis_id"],
        "language":                 row["language"],
        "code_preview":             row["input_code"][:120],
        "model":                    row["model"],
        "created_at":               row["created_at"],
        "original_time_complexity": r.get("original_time_complexity", ""),
        "new_time_complexity":      r.get("new_time_complexity", ""),
    }


def _sqlite_full(row) -> dict:
    return {
        "analysis_id": row["analysis_id"],
        "language":    row["language"],
        "input_code":  row["input_code"],
        "model":       row["model"],
        "created_at":  row["created_at"],
        "result":      json.loads(row["result"]),
    }
