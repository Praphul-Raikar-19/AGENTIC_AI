"""Client for triggering n8n webhooks and reading n8n workflow audit logs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx

from src.config import get_settings


def trigger_n8n_enquiry_webhook(payload: dict[str, Any]) -> dict[str, Any]:
    """Send an enquiry through the n8n intake webhook (which invokes /api/enquiries)."""
    settings = get_settings()
    url = settings.n8n_enquiry_webhook_url
    try:
        with httpx.Client(timeout=180.0) as client:
            resp = client.post(url, json=payload)
            return {
                "ok": resp.status_code < 400,
                "status_code": resp.status_code,
                "webhook_url": url,
                "response": resp.json() if resp.headers.get("content-type", "").startswith("application/json") else resp.text,
            }
    except Exception as exc:
        return {
            "ok": False,
            "status_code": 0,
            "webhook_url": url,
            "error": str(exc),
        }


def notify_n8n_staff_decision(payload: dict[str, Any]) -> dict[str, Any]:
    """Notify n8n decision webhook to log outcome and dispatch real email if approved."""
    settings = get_settings()
    url = settings.n8n_decision_webhook_url
    try:
        with httpx.Client(timeout=60.0) as client:
            resp = client.post(url, json=payload)
            try:
                body = resp.json()
            except Exception:
                body = {"raw_text": resp.text}
            return {
                "ok": resp.status_code < 400,
                "status_code": resp.status_code,
                "webhook_url": url,
                "response": body,
            }
    except Exception as exc:
        return {
            "ok": False,
            "status_code": 0,
            "webhook_url": url,
            "error": str(exc),
        }


def read_n8n_audit_logs() -> dict[str, list[dict[str, Any]]]:
    """Read JSONL intake/outcome logs written by n8n container volume (if present)."""
    settings = get_settings()
    logs: dict[str, list[dict[str, Any]]] = {"intake_logs": [], "outcome_logs": []}
    for key, filename in [
        ("intake_logs", "campus_enquiries_log.jsonl"),
        ("outcome_logs", "campus_outcomes_log.jsonl"),
    ]:
        path: Path = settings.n8n_files_dir / filename
        if path.exists():
            entries: list[dict[str, Any]] = []
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    entries.append(json.loads(line))
                except json.JSONDecodeError:
                    entries.append({"raw": line})
            logs[key] = entries
    return logs
