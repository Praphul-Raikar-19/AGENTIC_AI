"""Streamlit AppTest suite covering all 6 multipage views in offline and populated states."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

from streamlit.testing.v1 import AppTest
import streamlit as st

APP_PATH = Path(__file__).resolve().parent.parent / "src" / "ui" / "app.py"

PAGE_PATHS = [
    "pages/hitl_review.py",
    "pages/ticket_tracker.py",
    "pages/analytics.py",
    "pages/email_n8n.py",
    "pages/policy_explorer.py",
    "pages/enquiry_hub.py",
]


def _mock_populated_get(url: str, **kwargs):
    resp = MagicMock()
    resp.status_code = 200
    resp.raise_for_status = MagicMock()
    if url.endswith("/health"):
        resp.json.return_value = {
            "status": "ok",
            "a2a_specialist_healthy": True,
            "n8n_healthy": True,
            "documents_indexed": 6,
            "llm_provider": "ollama",
            "llm_model": "llama3.2:latest",
            "smtp_host": "smtp.gmail.com",
            "smtp_user": "staff@example.com",
            "smtp_is_sandbox": False,
            "smtp_configured": True,
        }
    elif url.endswith("/api/enquiries"):
        resp.json.return_value = [
            {
                "enquiry_id": "ENQ-UI-001",
                "student_name": "Diya Nair",
                "student_email": "diya@example.com",
                "query": "Can I waive late fees for 3 backlog papers?",
                "category": "examinations",
                "route_category": "escalate_conflict_or_missing",
                "workflow_status": "awaiting_human_approval",
                "source_channel": "n8n_webhook",
                "draft_response": "Flagged conflict between COE/2026/03 and DA/2026/03B.",
                "escalation_reasons": ["Unresolved Circular Conflict"],
                "conflicts_detected": [
                    {
                        "topic": "Supplementary Backlog Limit",
                        "doc_a": "COE/2026/03 (2026-03-05)",
                        "doc_b": "DA/2026/03B (2026-03-08)",
                        "summary": "2 papers vs 4 papers waiver.",
                        "is_resolved": False,
                        "resolution_note": "Escalate to Dean Academics.",
                    }
                ],
                "retrieved_passages": [
                    {
                        "source": "Circular_Dean_Academics_2026_03B.pdf",
                        "page": 1,
                        "section": "Section 1",
                        "effective_date": "2026-03-08",
                        "doc_code": "DA/2026/03B",
                        "issued_by": "Dean of Academics",
                        "score": 0.91,
                        "content": "Up to 4 supplementary exams with fee waiver for accredited internships.",
                    }
                ],
                "citations": [{"source": "Circular_Dean_Academics_2026_03B.pdf", "page": 1, "section": "Section 1", "quote": "..."}],
                "a2a_exchange": {"endpoint": "http://a2a-specialist:8001", "agent_card_name": "Policy Specialist", "task_id": "task-1", "status": "completed", "latency_ms": 1450.5},
                "trace_events": [{"node": "reviewer_node", "summary": "Escalated", "timestamp": "2026-12-21T10:00:00"}],
            },
            {
                "enquiry_id": "ENQ-UI-002",
                "student_name": "Aarav Sharma",
                "student_email": "aarav@example.com",
                "query": "UG library borrowing limit?",
                "category": "library",
                "route_category": "standard_verified",
                "workflow_status": "approved_dispatched",
                "human_decision": "approved",
                "staff_reviewer": "Dr. Meera Kulkarni",
                "source_channel": "n8n_webhook",
                "final_response": "Up to 6 books for 14 days.",
                "conflicts_detected": [],
                "retrieved_passages": [],
                "citations": [{"source": "Circular_Library_Update_2026_01.pdf", "page": 1, "section": "Section 1", "quote": "..."}],
                "a2a_exchange": {"task_id": "task-2", "latency_ms": 980.0},
                "email_verification": {"verified": True, "mailbox": "INBOX", "uid": "101", "message_id": "<101@gmail.com>"},
            },
        ]
    elif url.endswith("/api/documents"):
        resp.json.return_value = [
            {
                "source": "Academic_Regulations_Handbook_2025.pdf",
                "doc_code": "HANDBOOK-2025",
                "issued_by": "Academic Council",
                "effective_date": "2025-08-01",
                "page_count": 4,
                "sections": ["Section 1.1"],
                "embed_backend": "nomic-embed-text",
            }
        ]
    elif "/chunks" in url:
        resp.json.return_value = [
            {
                "page": 1,
                "section": "Section 1.1 Minimum Attendance",
                "doc_code": "HANDBOOK-2025",
                "content": "Minimum 75% attendance required.",
            }
        ]
    elif url.endswith("/api/n8n/logs"):
        resp.json.return_value = {
            "intake_logs": [{"enquiry_id": "ENQ-UI-001", "category": "examinations"}],
            "outcome_logs": [{"enquiry_id": "ENQ-UI-002", "email_sent": True}],
        }
    else:
        resp.json.return_value = {}
    return resp


def test_streamlit_app_renders_all_tabs_cleanly():
    st.cache_data.clear()
    with patch("httpx.Client.get", side_effect=OSError("backend offline in unit test")):
        at = AppTest.from_file(APP_PATH, default_timeout=45).run()
        assert not at.exception
        assert [m.value for m in at.metric] == ["0", "0", "0", "0"]

        for page_path in PAGE_PATHS:
            at.switch_page(page_path).run()
            assert not at.exception, f"Offline UI error on {page_path}: {at.exception}"


def test_streamlit_populated_multipage_analytics_and_hitl():
    st.cache_data.clear()
    with patch("httpx.Client.get", side_effect=_mock_populated_get):
        at = AppTest.from_file(APP_PATH, default_timeout=45).run()
        assert not at.exception
        assert [m.value for m in at.metric] == ["2", "1", "1", "1"]
        assert len(at.echarts_chart) == 2

        # Switch ambient lighting palette cleanly
        at.pills(key="lighting_mood").set_value("Solar Amber").run()
        assert not at.exception

        # Switch through conversational chat mode on Enquiry Hub
        at.segmented_control(key="enquiry_intake_mode").set_value(":material/chat: Live conversational assistant").run()
        assert not at.exception

        # Analytics page renders 6 ECharts visualizations (rings, orbit, bar, radar, line, sunburst)
        at.switch_page("pages/analytics.py").run()
        assert not at.exception
        assert len(at.echarts_chart) == 6

        # HITL workbench renders circular stepper, conflict comparator & form
        at.switch_page("pages/hitl_review.py").run()
        assert not at.exception
        assert len(at.form_submit_button) == 2

        # Ticket tracker, Email/n8n, Policy Explorer (sunburst)
        for page_path in ["pages/ticket_tracker.py", "pages/email_n8n.py", "pages/policy_explorer.py"]:
            at.switch_page(page_path).run()
            assert not at.exception
