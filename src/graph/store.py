"""Persistent SQLite case repository for HITL queue, state inspection, and audit logs."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.config import get_settings


def _cases_db_path() -> Path:
    return get_settings().checkpoint_db_path.parent / "campus_cases.sqlite"


def _connect() -> sqlite3.Connection:
    db_path = _cases_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS campus_cases (
            enquiry_id TEXT PRIMARY KEY,
            thread_id TEXT NOT NULL,
            student_name TEXT NOT NULL,
            student_email TEXT NOT NULL,
            query TEXT NOT NULL,
            category TEXT NOT NULL,
            route_category TEXT NOT NULL,
            workflow_status TEXT NOT NULL,
            needs_human_approval INTEGER NOT NULL,
            human_decision TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            state_json TEXT NOT NULL
        )
        """
    )
    conn.commit()
    return conn


def save_case_state(state: dict[str, Any]) -> None:
    now = datetime.now(timezone.utc).isoformat()
    enquiry_id = str(state["enquiry_id"])
    created_at = str(state.get("created_at") or now)
    conn = _connect()
    try:
        conn.execute(
            """
            INSERT OR REPLACE INTO campus_cases (
                enquiry_id, thread_id, student_name, student_email, query,
                category, route_category, workflow_status, needs_human_approval,
                human_decision, created_at, updated_at, state_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                enquiry_id,
                str(state.get("thread_id") or enquiry_id),
                str(state.get("student_name") or ""),
                str(state.get("student_email") or ""),
                str(state.get("query") or ""),
                str(state.get("category") or "general"),
                str(state.get("route_category") or ""),
                str(state.get("workflow_status") or "processing"),
                1 if state.get("needs_human_approval") else 0,
                str(state.get("human_decision") or ""),
                created_at,
                now,
                json.dumps(state, ensure_ascii=False, default=str),
            ),
        )
        conn.commit()
    finally:
        conn.close()


def get_case_state(enquiry_id: str) -> dict[str, Any] | None:
    conn = _connect()
    try:
        row = conn.execute(
            "SELECT state_json FROM campus_cases WHERE enquiry_id = ?",
            (enquiry_id,),
        ).fetchone()
        if not row:
            return None
        return json.loads(row[0])
    finally:
        conn.close()


def list_cases(status_filter: str | None = None) -> list[dict[str, Any]]:
    conn = _connect()
    try:
        if status_filter:
            rows = conn.execute(
                "SELECT state_json FROM campus_cases WHERE workflow_status = ? ORDER BY updated_at DESC",
                (status_filter,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT state_json FROM campus_cases ORDER BY updated_at DESC"
            ).fetchall()
        return [json.loads(r[0]) for r in rows]
    finally:
        conn.close()
