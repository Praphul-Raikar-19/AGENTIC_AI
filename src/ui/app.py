"""Multipage entrypoint for Campus Helpdesk Multi-Agent RAG Assistant."""

from __future__ import annotations

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import streamlit as st

from src.ui.shared import (
    A2A_URL,
    BACKEND_URL,
    N8N_UI_URL,
    clear_cached_views,
    extract_case_metrics,
    fetch_enquiries,
    fetch_health,
    render_architecture_dialog,
    settings,
)
from src.ui.visuals import (
    LIGHTING_MOODS,
    inject_luminous_layer_styles,
    render_hero_banner,
)

st.set_page_config(
    page_icon=":material/school:",
    layout="wide",
)

if "selected_enquiry_id" not in st.session_state:
    st.session_state["selected_enquiry_id"] = None
if "last_submission" not in st.session_state:
    st.session_state["last_submission"] = None
if "preset_choice" not in st.session_state:
    st.session_state["preset_choice"] = "Custom enquiry"
if "chat_messages" not in st.session_state:
    st.session_state["chat_messages"] = []
if "lighting_mood" not in st.session_state:
    st.session_state["lighting_mood"] = "Aurora Blue"

pages = [
    st.Page(
        "pages/enquiry_hub.py",
        title="Enquiry Hub",
        icon=":material/assistant:",
        default=True,
        help="Submit preset or custom student enquiries, or chat live with the multi-agent policy assistant.",
    ),
    st.Page(
        "pages/hitl_review.py",
        title="Staff HITL Review",
        icon=":material/fact_check:",
        help="Compare conflicting circulars side-by-side, inspect RAG/A2A proof, and approve or reject responses.",
    ),
    st.Page(
        "pages/ticket_tracker.py",
        title="Ticket Tracker",
        icon=":material/track_changes:",
        help="Search and filter all student tickets, open audit side-drawers, and export CSV reports.",
    ),
    st.Page(
        "pages/analytics.py",
        title="Analytics",
        icon=":material/analytics:",
        help="Interactive Apache ECharts circular rings, sunburst, radar, and telemetry metrics.",
    ),
    st.Page(
        "pages/email_n8n.py",
        title="Email & n8n Tools",
        icon=":material/mark_email_read:",
        help="Inspect n8n webhook audit logs, outbound Gmail SMTP status, and run live IMAP INBOX verification.",
    ),
    st.Page(
        "pages/policy_explorer.py",
        title="Policy Explorer",
        icon=":material/menu_book:",
        help="Browse indexed PDF sections, inspect circular conflicts, and test Hybrid RAG retrieval thresholds.",
    ),
]

current_page = st.navigation(pages, position="top")

health = fetch_health(BACKEND_URL)
cases = fetch_enquiries(BACKEND_URL)
metrics = extract_case_metrics(cases)

backend_up = health.get("status") == "ok"
a2a_up = bool(health.get("a2a_specialist_healthy"))
n8n_up = bool(health.get("n8n_healthy"))
smtp_host = health.get("smtp_host", settings.smtp_host)
smtp_is_sandbox = bool(health.get("smtp_is_sandbox", "ethereal.email" in smtp_host.lower()))

with st.sidebar:
    st.markdown("### Northbridge Campus MAS")
    st.caption("CrewAI · LangGraph HITL · A2A · Hybrid RAG · n8n")

    mood = st.pills(
        "Ambient lighting palette",
        list(LIGHTING_MOODS.keys()),
        key="lighting_mood",
    )

    smtp_label = (
        ":orange-badge[Ethereal sandbox]"
        if smtp_is_sandbox
        else (":green-badge[Gmail SMTP live]" if health.get("smtp_configured") else ":red-badge[Not configured]")
    )

    st.table(
        {
            ":material/api: FastAPI backend": ":green-badge[Online]" if backend_up else ":red-badge[Offline]",
            ":material/hub: A2A specialist": ":green-badge[Online]" if a2a_up else ":red-badge[Offline]",
            ":material/webhook: n8n engine": ":green-badge[Online]" if n8n_up else ":orange-badge[Offline]",
            ":material/mail: Email transport": smtp_label,
            ":material/library_books: Indexed PDFs": str(health.get("documents_indexed", 0)),
            ":material/psychology: LLM model": f"{health.get('llm_provider', 'ollama')} / {health.get('llm_model', 'llama3.2')}",
        },
        border="horizontal",
        width="content",
        alt="Live system health for FastAPI, A2A Specialist, n8n, email transport, PDFs, and Ollama LLM",
    )

    with st.container(horizontal=True):
        if st.button("Refresh", icon=":material/refresh:", width="stretch"):
            clear_cached_views()
            st.rerun()
        if st.button("Architecture", icon=":material/account_tree:", width="stretch"):
            render_architecture_dialog()

    st.link_button("Open n8n editor (:5678)", N8N_UI_URL, icon=":material/open_in_new:", width="stretch")
    st.link_button(
        "View A2A Agent Card",
        f"{A2A_URL}/.well-known/agent-card.json",
        icon=":material/badge:",
        width="stretch",
    )

inject_luminous_layer_styles(mood)

render_hero_banner(
    current_page.title,
    "Northbridge Institute of Technology · Multi-Agent Student Enquiry Management, "
    "Circular Conflict Resolution, Interactive Analytics & Automated Gmail Dispatch",
    health=health,
    metrics=metrics,
    mood_name=mood,
)

if not backend_up:
    st.error(
        f"FastAPI backend at {BACKEND_URL} is unreachable. Start the A2A specialist server and FastAPI backend first.",
        title="Backend service offline",
    )
elif smtp_is_sandbox:
    st.warning(
        f"SMTP is pointed to `{smtp_host}` (`{health.get('smtp_user', '')}`). "
        "Ethereal intercepts mail for testing and will NOT deliver to external Gmail inboxes.",
        title="Sandbox email mode active",
    )

with st.container(key="hero_metric_row"):
    with st.grid(4, gap="medium"):
        st.metric(
            "Total enquiries",
            metrics["total"],
            delta=f"{metrics['imap_verified']} IMAP verified" if metrics["total"] else None,
            chart_data=metrics["spark_total"] or None,
            chart_type="bar",
            border=True,
            height="stretch",
        )
        st.metric(
            "Pending staff review",
            metrics["pending"],
            delta="Needs HITL action" if metrics["pending"] else None,
            border=True,
            height="stretch",
        )
        st.metric(
            "Approved & dispatched",
            metrics["approved"],
            delta=f"{metrics['approval_rate']}% approval rate" if metrics["decided"] else None,
            border=True,
            height="stretch",
        )
        st.metric(
            "Unresolved conflicts",
            metrics["conflicts_unresolved"],
            delta=f"{metrics['conflicts_resolved']} resolved by date" if metrics["conflicts_resolved"] else None,
            border=True,
            height="stretch",
        )

current_page.run()
