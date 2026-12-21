"""Streamlit Web UI for Campus Helpdesk Multi-Agent RAG Assistant."""

from __future__ import annotations

import os
from pathlib import Path
import sys
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import httpx
import streamlit as st

from src.config import get_settings

settings = get_settings()
BACKEND_URL = os.environ.get("BACKEND_URL", settings.backend_url).rstrip("/")
DEFAULT_TEST_EMAIL = settings.test_inbox_email or settings.gmail_user or "student@example.com"

PRESET_ENQUIRIES: dict[str, str] = {
    "Library borrowing & overdue fine (superseded circular)": (
        "How many books can an undergraduate student borrow from the central library, "
        "and what is the overdue fine per day?"
    ),
    "Medical attendance condonation (exceptional case)": (
        "My theory attendance is 67% and laboratory attendance is 74% due to hospitalization. "
        "Can I get medical condonation to write the end-semester examinations?"
    ),
    "Internship exam waiver & 3 backlogs (circular conflict)": (
        "I missed regular exam registration because of an accredited semester internship and I "
        "have 3 backlog papers. Can I get a late fee waiver and register for all 3 supplementary exams?"
    ),
    "Hostel pet rules (missing policy evidence)": (
        "Are students allowed to keep pets in campus hostel rooms or bring electric scooters inside academic blocks?"
    ),
}

st.set_page_config(
    page_title="Campus helpdesk multi-agent assistant",
    page_icon=":material/school:",
    layout="wide",
)

st.session_state.setdefault("selected_enquiry_id", None)
st.session_state.setdefault("last_submission", None)
st.session_state.setdefault("preset_choice", "Custom enquiry")


@st.cache_resource
def get_http_client() -> httpx.Client:
    is_local_http = BACKEND_URL.startswith("http://")
    return httpx.Client(timeout=10.0, verify=not is_local_http, trust_env=False)


@st.cache_data(ttl="5s")
def _fetch_health_cached(backend_url: str) -> dict[str, Any]:
    r = get_http_client().get(f"{backend_url}/health", timeout=5.0)
    r.raise_for_status()
    return r.json()


def fetch_health(backend_url: str) -> dict[str, Any]:
    try:
        return _fetch_health_cached(backend_url)
    except Exception as exc:
        _fetch_health_cached.clear()
        return {"status": "offline", "error": str(exc)}


@st.cache_data(ttl="5s")
def fetch_enquiries(backend_url: str) -> list[dict[str, Any]]:
    try:
        r = get_http_client().get(f"{backend_url}/api/enquiries", timeout=5.0)
        r.raise_for_status()
        return r.json()
    except Exception:
        return []


@st.cache_data(ttl="15s")
def fetch_documents(backend_url: str) -> list[dict[str, Any]]:
    try:
        r = get_http_client().get(f"{backend_url}/api/documents", timeout=5.0)
        r.raise_for_status()
        return r.json()
    except Exception:
        return []


@st.cache_data(ttl="5s")
def fetch_n8n_logs(backend_url: str) -> dict[str, Any]:
    try:
        r = get_http_client().get(f"{backend_url}/api/n8n/logs", timeout=5.0)
        r.raise_for_status()
        return r.json()
    except Exception:
        return {"intake_logs": [], "outcome_logs": []}


def clear_cached_views() -> None:
    _fetch_health_cached.clear()
    fetch_enquiries.clear()
    fetch_n8n_logs.clear()


def render_status_label(status: str) -> str:
    mapping = {
        "awaiting_human_approval": ":orange-badge[Awaiting staff approval]",
        "approved_dispatched": ":green-badge[Approved & dispatched]",
        "approved_dispatch_failed": ":red-badge[Approved (email send failed)]",
        "rejected_logged": ":red-badge[Rejected & logged]",
        "auto_approved_standard": ":green-badge[Auto-approved]",
    }
    return mapping.get(status, f":blue-badge[{status}]")


health = fetch_health(BACKEND_URL)
cases = fetch_enquiries(BACKEND_URL)

with st.sidebar:
    st.markdown("### System health")
    backend_up = health.get("status") == "ok"
    a2a_up = bool(health.get("a2a_specialist_healthy"))
    n8n_up = bool(health.get("n8n_healthy"))

    smtp_host = health.get("smtp_host", settings.smtp_host)
    smtp_is_sandbox = bool(health.get("smtp_is_sandbox", "ethereal.email" in smtp_host.lower()))
    smtp_label = (
        ":orange-badge[Ethereal sandbox]"
        if smtp_is_sandbox
        else (":green-badge[Real SMTP]" if health.get("smtp_configured") else ":red-badge[Not configured]")
    )

    st.table(
        {
            "FastAPI backend": ":green-badge[Online]" if backend_up else ":red-badge[Offline]",
            "A2A specialist (:8001)": ":green-badge[Online]" if a2a_up else ":red-badge[Offline]",
            "n8n workflow (:5678)": ":green-badge[Online]" if n8n_up else ":orange-badge[Offline]",
            "Email transport": smtp_label,
            "Indexed PDFs": str(health.get("documents_indexed", 0)),
            "LLM backend": f"{health.get('llm_provider', 'ollama')} / {health.get('llm_model', 'llama3.2')}",
        },
        border="horizontal",
        width="content",
        alt="Service health metrics for FastAPI backend, A2A specialist, n8n, PDFs, and LLM",
    )
    if st.button("Refresh status", icon=":material/refresh:", width="stretch"):
        clear_cached_views()
        st.rerun()

    st.caption("Northbridge Institute of Technology - CrewAI, LangGraph, A2A, RAG & n8n")

st.title("Campus helpdesk multi-agent assistant")
st.caption(
    "Enquiry agent, separate-process A2A Policy Specialist, Response Reviewer, "
    "LangGraph HITL workflow, hybrid RAG citations, and n8n email dispatch."
)

if not backend_up:
    st.error(
        f"FastAPI backend at {BACKEND_URL} is unreachable. Start the A2A specialist server "
        "and FastAPI backend first.",
        title="Backend service offline",
    )
elif smtp_is_sandbox:
    st.warning(
        f"SMTP is currently set to `{smtp_host}` (`{health.get('smtp_user', '')}`). "
        "Ethereal intercepts mail for testing and will NOT deliver to external Gmail inboxes. "
        "Run `python scripts/configure_gmail.py` to switch `.env` and n8n to real Gmail SMTP (`smtp.gmail.com`).",
        title="Sandbox email mode active (no external Gmail delivery)",
    )

pending_count = sum(1 for c in cases if c.get("workflow_status") == "awaiting_human_approval")
approved_count = sum(1 for c in cases if c.get("workflow_status") == "approved_dispatched")
conflict_count = sum(
    1
    for c in cases
    if any(not cf.get("is_resolved", True) for cf in c.get("conflicts_detected", []))
)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total enquiries", len(cases), border=True, height="stretch")
c2.metric("Pending staff review", pending_count, border=True, height="stretch")
c3.metric("Approved & sent", approved_count, border=True, height="stretch")
c4.metric("Unresolved conflicts", conflict_count, border=True, height="stretch")

active_section = st.segmented_control(
    "Workspace section",
    [
        "Submit enquiry",
        "Staff HITL review queue",
        "Email verification & n8n logs",
        "Policy knowledge base",
    ],
    default="Submit enquiry",
    key="active_section",
    label_visibility="collapsed",
)

if active_section == "Submit enquiry":
    with st.container(border=True):
        st.subheader("New student enquiry")
        preset_choice = st.selectbox(
            "Load sample scenario",
            ["Custom enquiry"] + list(PRESET_ENQUIRIES.keys()),
            key="preset_choice",
        )
        default_query = (
            PRESET_ENQUIRIES[preset_choice]
            if preset_choice in PRESET_ENQUIRIES
            else ""
        )

        with st.form("enquiry_form", border=False):
            col_a, col_b = st.columns(2)
            student_name = col_a.text_input("Student name", value="Aarav Sharma")
            student_email = col_b.text_input(
                "Recipient test email",
                value=DEFAULT_TEST_EMAIL,
                help="Approved output will be sent here by n8n SMTP.",
            )
            query_text = st.text_area(
                "Enquiry question",
                value=default_query,
                height=110,
                placeholder="Ask about attendance, examinations, fees, library rules, or special petitions...",
            )
            dispatch_mode = st.segmented_control(
                "Intake trigger mode",
                ["Trigger via n8n webhook", "Direct backend API"],
                default="Trigger via n8n webhook" if n8n_up else "Direct backend API",
            )
            submitted = st.form_submit_button(
                "Run multi-agent workflow",
                type="primary",
                icon=":material/send:",
            )

        if submitted:
            if not query_text.strip() or not student_email.strip():
                st.warning("Please enter both a recipient email and an enquiry question.")
            else:
                endpoint = (
                    f"{BACKEND_URL}/api/enquiries/via-n8n"
                    if dispatch_mode == "Trigger via n8n webhook"
                    else f"{BACKEND_URL}/api/enquiries"
                )
                with st.spinner("Running Enquiry Agent -> A2A Specialist -> Reviewer Agent..."):
                    try:
                        resp = httpx.post(
                            endpoint,
                            json={
                                "student_name": student_name.strip(),
                                "student_email": student_email.strip(),
                                "query": query_text.strip(),
                                "source_channel": "streamlit_ui",
                            },
                            timeout=240.0,
                        )
                        resp.raise_for_status()
                        data = resp.json()
                        # n8n wrapper returns {'ok': ..., 'response': {...}}
                        state_obj = data.get("response") if isinstance(data, dict) and "response" in data and "enquiry_id" not in data else data
                        st.session_state["last_submission"] = state_obj
                        if isinstance(state_obj, dict) and state_obj.get("enquiry_id"):
                            st.session_state["selected_enquiry_id"] = state_obj["enquiry_id"]
                        clear_cached_views()
                        st.success(
                            f"Processed enquiry {state_obj.get('enquiry_id', '')} "
                            f"(route: {state_obj.get('route_category', 'unknown')}).",
                            title="Workflow completed",
                        )
                    except Exception as exc:
                        st.error(f"Workflow execution failed: {exc}", title="Execution error")

    last_sub = st.session_state.get("last_submission")
    if isinstance(last_sub, dict) and last_sub.get("enquiry_id"):
        with st.container(border=True):
            st.subheader(f"Latest result: {last_sub['enquiry_id']}")
            st.markdown(
                f"**Status:** {render_status_label(last_sub.get('workflow_status', ''))} | "
                f"**Category:** `{last_sub.get('category', '')}` | "
                f"**Route:** `{last_sub.get('route_category', '')}`"
            )
            if last_sub.get("escalation_reasons"):
                st.warning(
                    "\n".join(f"- {r}" for r in last_sub["escalation_reasons"]),
                    title="Human staff approval required",
                )
            st.text_area(
                "Reviewed draft response",
                value=last_sub.get("draft_response", ""),
                height=180,
                disabled=True,
                key="last_draft_preview",
            )
            cits = last_sub.get("citations") or []
            if cits:
                cit_rows = [
                    {
                        "Document": c.get("source"),
                        "Page": c.get("page"),
                        "Section": c.get("section"),
                        "Excerpt": c.get("quote", "")[:140],
                    }
                    for c in cits
                ]
                st.dataframe(
                    cit_rows,
                    hide_index=True,
                    alt="Verified RAG citations supporting the latest draft response",
                )

elif active_section == "Staff HITL review queue":
    if not cases:
        st.info("No enquiries submitted yet. Submit one in the Submit enquiry tab.")
    else:
        status_filter = st.pills(
            "Filter by status",
            ["All", "awaiting_human_approval", "approved_dispatched", "rejected_logged"],
            default="All",
        )
        filtered = (
            cases
            if status_filter in (None, "All")
            else [c for c in cases if c.get("workflow_status") == status_filter]
        )
        if not filtered:
            st.info(f"No cases with status '{status_filter}'.")
        else:
            options = {
                f"{c['enquiry_id']} | {c.get('workflow_status')} | {c.get('query', '')[:65]}": c["enquiry_id"]
                for c in filtered
            }
            option_labels = list(options.keys())
            default_idx = 0
            sel_id = st.session_state.get("selected_enquiry_id")
            for idx, lbl in enumerate(option_labels):
                if options[lbl] == sel_id:
                    default_idx = idx
                    break

            chosen_label = st.selectbox("Select case to review", option_labels, index=default_idx)
            chosen_id = options[chosen_label]
            st.session_state["selected_enquiry_id"] = chosen_id
            case = next((c for c in cases if c["enquiry_id"] == chosen_id), filtered[0])

            left_col, right_col = st.columns([1.15, 1.0], gap="medium")

            with left_col:
                with st.container(border=True):
                    st.subheader(f"Case {case['enquiry_id']}")
                    st.markdown(
                        f"**Student:** {case.get('student_name')} (`{case.get('student_email')}`)  \n"
                        f"**Status:** {render_status_label(case.get('workflow_status', ''))}  \n"
                        f"**Route:** `{case.get('route_category')}` | **Channel:** `{case.get('source_channel')}`"
                    )
                    st.markdown(f"**Question:** {case.get('query')}")

                    if case.get("escalation_reasons"):
                        st.warning(
                            "\n".join(f"- {r}" for r in case["escalation_reasons"]),
                            title="Escalation reasons",
                        )

                    conflicts = case.get("conflicts_detected") or []
                    if conflicts:
                        st.markdown("#### Circular conflict & amendment analysis")
                        for cf in conflicts:
                            resolved_tag = "Resolved amendment" if cf.get("is_resolved") else "UNRESOLVED CONFLICT"
                            st.info(
                                f"**{cf.get('doc_a')}** vs **{cf.get('doc_b')}**\n\n"
                                f"{cf.get('summary')}\n\n"
                                f"*Note:* {cf.get('resolution_note')}",
                                title=f"{resolved_tag}: {cf.get('topic')}",
                            )

                with st.container(border=True):
                    st.subheader("Staff approval or rejection")
                    current_status = case.get("workflow_status", "")
                    if current_status in ("approved_dispatched", "approved_dispatch_failed", "rejected_logged"):
                        if current_status == "approved_dispatch_failed":
                            n8n_err = (case.get("n8n_dispatch_result") or {}).get("error") or str(
                                case.get("n8n_dispatch_result") or "n8n SMTP dispatch failed"
                            )
                            st.error(
                                f"Decision approved by **{case.get('staff_reviewer', '')}**, "
                                f"but n8n email dispatch failed:\n\n`{n8n_err}`",
                                title="Email dispatch failed",
                            )
                        else:
                            n8n_resp = (case.get("n8n_dispatch_result") or {}).get("response") or {}
                            msg_id = n8n_resp.get("smtp_message_id", "") if isinstance(n8n_resp, dict) else ""
                            st.success(
                                f"Decision already recorded: **{case.get('human_decision', '').upper()}** "
                                f"by **{case.get('staff_reviewer', '')}**.\n\n"
                                f"Staff notes: {case.get('staff_notes') or 'None'}"
                                + (f"\n\nSMTP Message-ID: `{msg_id}`" if msg_id else ""),
                                title="Final staff decision recorded",
                            )
                            if msg_id.endswith("@ethereal.email>"):
                                st.warning(
                                    f"Captured in Ethereal sandbox (`{msg_id}`), NOT delivered to external Gmail.",
                                    title="Ethereal sandbox capture",
                                )
                        st.text_area(
                            "Final recorded response",
                            value=case.get("final_response", case.get("draft_response", "")),
                            height=180,
                            disabled=True,
                            key=f"final_ro_{chosen_id}",
                        )
                    else:
                        with st.form(f"hitl_form_{chosen_id}", border=False):
                            staff_name = st.text_input(
                                "Staff reviewer name",
                                value="Dr. Meera Kulkarni (Academic Staff)",
                            )
                            edited_response = st.text_area(
                                "Response to student (editable before approval)",
                                value=case.get("draft_response", ""),
                                height=210,
                            )
                            staff_notes = st.text_input(
                                "Staff adjudication notes / rejection reason",
                                placeholder="e.g., Approved internship concession under DA/2026/03B after mentor check.",
                            )
                            with st.container(horizontal=True):
                                approve_btn = st.form_submit_button(
                                    "Approve & send email via n8n",
                                    type="primary",
                                    icon=":material/check_circle:",
                                )
                                reject_btn = st.form_submit_button(
                                    "Reject & log via n8n",
                                    icon=":material/cancel:",
                                )

                        if approve_btn or reject_btn:
                            decision = "approved" if approve_btn else "rejected"
                            with st.spinner(f"Resuming LangGraph checkpoint and notifying n8n ({decision})..."):
                                try:
                                    r = httpx.post(
                                        f"{BACKEND_URL}/api/enquiries/{chosen_id}/decision",
                                        json={
                                            "decision": decision,
                                            "staff_name": staff_name.strip(),
                                            "staff_notes": staff_notes.strip(),
                                            "edited_response": edited_response,
                                        },
                                        timeout=90.0,
                                    )
                                    r.raise_for_status()
                                    clear_cached_views()
                                    st.success(
                                        f"Case {chosen_id} marked '{decision}' and logged to n8n.",
                                        title="HITL decision applied",
                                    )
                                    st.rerun()
                                except Exception as exc:
                                    st.error(f"Decision submission failed: {exc}", title="HITL error")

            with right_col:
                with st.container(border=True):
                    st.subheader("RAG citations & passages")
                    passages = case.get("retrieved_passages") or []
                    if passages:
                        p_rows = [
                            {
                                "Source PDF": p.get("source"),
                                "Page": p.get("page"),
                                "Section": p.get("section"),
                                "Date": p.get("effective_date"),
                                "Score": p.get("score"),
                            }
                            for p in passages
                        ]
                        st.dataframe(
                            p_rows,
                            hide_index=True,
                            alt="Retrieved campus policy chunks with page, section, and relevance score",
                        )
                        for i, p in enumerate(passages, start=1):
                            exp = st.expander(
                                f"[{i}] {p.get('source')} (p.{p.get('page')}, {p.get('section')})",
                                on_change="rerun",
                            )
                            if exp.open:
                                with exp:
                                    st.caption(
                                        f"Doc code: {p.get('doc_code')} | Issued by: {p.get('issued_by')} | Effective: {p.get('effective_date')}"
                                    )
                                    st.write(p.get("content", ""))
                    else:
                        st.info("No relevant RAG passages met the threshold (missing evidence).")

                with st.container(border=True):
                    st.subheader("A2A protocol exchange & trace")
                    a2a_ex = case.get("a2a_exchange") or {}
                    if a2a_ex:
                        st.table(
                            {
                                "A2A Endpoint": a2a_ex.get("endpoint", ""),
                                "Agent Card": a2a_ex.get("agent_card_name", ""),
                                "Task ID": a2a_ex.get("task_id", ""),
                                "Status": a2a_ex.get("status", ""),
                                "Latency (ms)": str(a2a_ex.get("latency_ms", "")),
                            },
                            border="horizontal",
                            width="content",
                            alt="Summary metadata for the A2A JSON-RPC exchange with the Policy Specialist",
                        )
                        req_exp = st.expander("Inspect raw A2A JSON-RPC request & response", on_change="rerun")
                        if req_exp.open:
                            with req_exp:
                                st.markdown("**Agent Card**")
                                st.json(a2a_ex.get("agent_card_raw", {}))
                                st.markdown("**JSON-RPC Request**")
                                st.json(a2a_ex.get("request_payload", {}))
                                st.markdown("**JSON-RPC Response**")
                                st.json(a2a_ex.get("response_payload", {}))

                    trace = case.get("trace_events") or []
                    if trace:
                        t_rows = [
                            {
                                "Node": t.get("node"),
                                "Summary": t.get("summary"),
                                "Timestamp": t.get("timestamp", "")[:19],
                            }
                            for t in trace
                        ]
                        st.dataframe(
                            t_rows,
                            hide_index=True,
                            alt="Chronological LangGraph workflow node execution trace",
                        )

elif active_section == "Email verification & n8n logs":
    with st.container(border=True):
        st.subheader("Verify real test-inbox receipt (IMAP)")
        dispatched = [c for c in cases if c.get("workflow_status") == "approved_dispatched"]
        check_pool = dispatched or cases
        if not check_pool:
            st.info("No processed cases available for email verification yet.")
        else:
            sel_ver_id = st.selectbox(
                "Select enquiry ID to verify in test inbox",
                [c["enquiry_id"] for c in check_pool],
                key="verify_email_select",
            )
            if st.button(
                "Verify inbox receipt via IMAP",
                type="primary",
                icon=":material/mark_email_read:",
            ):
                with st.spinner("Connecting to IMAP SSL mailbox to verify delivered message..."):
                    try:
                        vr = httpx.post(
                            f"{BACKEND_URL}/api/enquiries/{sel_ver_id}/verify-email",
                            timeout=30.0,
                        )
                        vr.raise_for_status()
                        clear_cached_views()
                    except Exception as exc:
                        st.error(f"Verification request failed: {exc}", title="IMAP error")

            sel_case = next((c for c in check_pool if c["enquiry_id"] == sel_ver_id), None)
            ver = (sel_case or {}).get("email_verification")
            if ver:
                if ver.get("verified"):
                    st.success(
                        f"Verified real message arrival in **{ver.get('mailbox')}** "
                        f"(IMAP UID `{ver.get('uid')}`, Message-ID `{ver.get('message_id')}`).",
                        title="Inbox receipt confirmed",
                    )
                    st.table(
                        {
                            "Mailbox": ver.get("mailbox", ""),
                            "Subject": ver.get("subject", ""),
                            "From": ver.get("from_addr", ""),
                            "To": ver.get("to_addr", ""),
                            "Date": ver.get("date_header", ""),
                            "Message-ID": ver.get("message_id", ""),
                        },
                        border="horizontal",
                        width="content",
                        alt="Verified IMAP email receipt headers from the test inbox",
                    )
                    st.text_area(
                        "Delivered email body preview",
                        value=ver.get("body_preview", ""),
                        height=180,
                        disabled=True,
                    )
                else:
                    st.warning(ver.get("error", "Message not found yet."), title="Not verified")

    with st.container(border=True):
        st.subheader("n8n workflow audit logs")
        logs = fetch_n8n_logs(BACKEND_URL)
        intake_logs = logs.get("intake_logs") or []
        outcome_logs = logs.get("outcome_logs") or []
        col_i, col_o = st.columns(2)
        with col_i:
            st.markdown(f"**n8n intake logs ({len(intake_logs)})**")
            if intake_logs:
                st.dataframe(
                    intake_logs,
                    hide_index=True,
                    alt="n8n webhook intake log entries",
                )
            else:
                st.caption("No intake log entries written yet.")
        with col_o:
            st.markdown(f"**n8n outcome & email dispatch logs ({len(outcome_logs)})**")
            if outcome_logs:
                st.dataframe(
                    outcome_logs,
                    hide_index=True,
                    alt="n8n human-decision outcome and SMTP dispatch logs",
                )
            else:
                st.caption("No outcome log entries written yet.")

elif active_section == "Policy knowledge base":
    with st.container(border=True):
        with st.container(horizontal=True, vertical_alignment="bottom"):
            st.subheader("Indexed college policy documents")
            if st.button("Rebuild RAG index", icon=":material/sync:"):
                with st.spinner("Re-parsing PDFs and recomputing embeddings..."):
                    r = httpx.post(f"{BACKEND_URL}/api/documents/reindex", timeout=60.0)
                    r.raise_for_status()
                    fetch_documents.clear()
                    st.success("Rebuilt RAG vector index.", title="Index updated")

        docs = fetch_documents(BACKEND_URL)
        if docs:
            docs_rows = [
                {
                    "PDF Document": d["source"],
                    "Code": d["doc_code"],
                    "Issuing Office": d["issued_by"],
                    "Effective Date": d["effective_date"],
                    "Pages": d["page_count"],
                    "Sections": len(d["sections"]),
                    "Embedder": d.get("embed_backend", ""),
                }
                for d in docs
            ]
            st.dataframe(
                docs_rows,
                hide_index=True,
                alt="Catalog of indexed Northbridge campus policy PDFs and circulars",
            )

    with st.container(border=True):
        st.subheader("Test hybrid RAG search")
        with st.form("rag_test_form", border=False):
            with st.container(horizontal=True, vertical_alignment="bottom"):
                rag_q = st.text_input(
                    "Search campus rules",
                    placeholder="e.g., medical condonation lab attendance or library overdue fine",
                )
                search_btn = st.form_submit_button("Search", icon=":material/search:")
        if search_btn and rag_q.strip():
            sr = httpx.get(
                f"{BACKEND_URL}/api/rag/search",
                params={"q": rag_q.strip(), "top_k": 6},
                timeout=20.0,
            )
            sr.raise_for_status()
            hits = sr.json()
            if not hits:
                st.warning("No matching passages found above relevance threshold.")
            else:
                for h in hits:
                    with st.container(border=True):
                        st.markdown(
                            f"**{h['source']}** | Page {h['page']} | {h['section']} | "
                            f"Score `{h['score']}` | Effective `{h['effective_date']}`"
                        )
                        st.write(h["content"])
