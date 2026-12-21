"""Shared API clients, data helpers, analytics builders, and dialogs for Campus Helpdesk UI."""

from __future__ import annotations

import csv
import io
import json
import os
from pathlib import Path
import sys
from typing import Any

import httpx
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.config import get_settings

settings = get_settings()
BACKEND_URL = os.environ.get("BACKEND_URL", settings.backend_url).rstrip("/")
N8N_UI_URL = "http://127.0.0.1:5678"
A2A_URL = os.environ.get("A2A_SERVER_URL", settings.a2a_server_url).rstrip("/")
DEFAULT_TEST_EMAIL = settings.test_inbox_email or settings.gmail_user or "student@example.com"
DOCUMENTS_DIR = ROOT_DIR / "data" / "documents"

PRESET_ENQUIRIES: dict[str, dict[str, str]] = {
    "Library borrowing & fine": {
        "icon": ":material/local_library:",
        "category": "Library",
        "tag": "Supersession",
        "student": "Aarav Sharma",
        "query": (
            "How many books can an undergraduate student borrow from the central library, "
            "and what is the overdue fine per day?"
        ),
    },
    "Medical condonation (67% / 74%)": {
        "icon": ":material/medical_services:",
        "category": "Attendance",
        "tag": "Exceptional HITL",
        "student": "Rohan Verma",
        "query": (
            "My theory attendance is 67% and laboratory attendance is 74% due to hospitalization. "
            "Can I get medical condonation to write the end-semester examinations?"
        ),
    },
    "Internship exam waiver & 3 backlogs": {
        "icon": ":material/warning:",
        "category": "Examinations",
        "tag": "Circular conflict",
        "student": "Diya Nair",
        "query": (
            "I missed regular exam registration because of an accredited semester internship and I "
            "have 3 backlog papers. Can I get a late fee waiver and register for all 3 supplementary exams?"
        ),
    },
    "Tuition fee installment & refund": {
        "icon": ":material/payments:",
        "category": "Fees",
        "tag": "Installment rules",
        "student": "Ananya Krishnan",
        "query": (
            "Can I pay my semester tuition fees in two installments after a 45-day medical fee deferment, "
            "and does an INR 18,000 refund require staff approval?"
        ),
    },
    "Merit scholarship continuation": {
        "icon": ":material/workspace_premium:",
        "category": "Scholarships",
        "tag": "Eligibility",
        "student": "Kabir Mehta",
        "query": (
            "What minimum CGPA and attendance floor are needed to renew a Merit Scholarship under FIN/2026/01?"
        ),
    },
    "Hostel pets (missing evidence)": {
        "icon": ":material/pets:",
        "category": "Out of scope",
        "tag": "Zero hallucination",
        "student": "Sneha Iyer",
        "query": (
            "Are students allowed to keep pets in campus hostel rooms or bring electric scooters inside academic blocks?"
        ),
    },
}

STAFF_NOTE_TEMPLATES: dict[str, str] = {
    "Approve 2026 circular": "Verified 2026 amendment circular supersedes the 2025 Handbook baseline.",
    "Approve internship waiver (DA/2026/03B)": (
        "Adjudicated inter-office conflict (COE/2026/03 vs DA/2026/03B) in favor of accredited "
        "internship concession after faculty mentor verification."
    ),
    "Hold: CMO medical proof": (
        "Rejected pending Campus Medical Officer countersigned certificate within 7 days under AC/2026/02 Section 1 "
        "and Vice-Chancellor exception for lab attendance <75%."
    ),
    "Hold: Policy clarification": (
        "Paused for Registrar / Hostel Warden policy directive; no authoritative document exists in current corpus."
    ),
}

POLICY_GOVERNANCE_ROWS: list[dict[str, str]] = [
    {
        "Code": "HANDBOOK-2025",
        "Document": "Academic_Regulations_Handbook_2025.pdf",
        "Authority": "Academic Council",
        "Effective": "2025-08-01",
        "Relationship": "Baseline",
        "Governance Rule": "4-page master regulations covering Attendance (p.1), Exams (p.2), Fees (p.3), Library (p.4).",
    },
    {
        "Code": "LIB/2026/01",
        "Document": "Circular_Library_Update_2026_01.pdf",
        "Authority": "Chief Librarian",
        "Effective": "2026-01-18",
        "Relationship": "Supersedes Handbook S4.1-4.2",
        "Governance Rule": "Raises UG limit to 6 books (14 days) and overdue fine to INR 10/day after 2-day grace.",
    },
    {
        "Code": "FIN/2026/01",
        "Document": "Circular_Fee_Installment_Scholarship_2026_01.pdf",
        "Authority": "Finance Office",
        "Effective": "2026-01-25",
        "Relationship": "Supersedes Handbook S3.1-3.2",
        "Governance Rule": "Allows 2 installments, 45-day deferment, and requires staff approval for >INR 10k refunds.",
    },
    {
        "Code": "AC/2026/02",
        "Document": "Circular_Attendance_Amendment_2026_02.pdf",
        "Authority": "Academic Council",
        "Effective": "2026-02-10",
        "Relationship": "Supersedes Handbook S1.2-1.3",
        "Governance Rule": "Raises theory condonation floor to 70%, enforces 7-day CMO notice, and bars routine <75% lab waiver.",
    },
    {
        "Code": "COE/2026/03",
        "Document": "Circular_Exam_Controller_2026_03.pdf",
        "Authority": "Controller of Examinations",
        "Effective": "2026-03-05",
        "Relationship": "Conflicts with DA/2026/03B",
        "Governance Rule": "Sets INR 1,500 late fee, bans counter waivers, and caps supplementary registration at 2 papers.",
    },
    {
        "Code": "DA/2026/03B",
        "Document": "Circular_Dean_Academics_2026_03B.pdf",
        "Authority": "Dean of Academics",
        "Effective": "2026-03-08",
        "Relationship": "Mandatory HITL conflict escalation",
        "Governance Rule": "Grants 4 backlog papers & 100% late-fee waiver for accredited internships without rescinding COE/2026/03.",
    },
]

ARCHITECTURE_MERMAID = """
flowchart LR
    UI["Streamlit UI / Chat (:8501)"] --> N8N_IN["n8n Intake Webhook (:5678)"]
    N8N_IN --> API["FastAPI + LangGraph (:8000)"]
    API --> ENQ["Enquiry Agent (CrewAI) + Hybrid RAG"]
    ENQ --> A2A["A2A Policy Specialist (:8001)"]
    A2A --> REV["Response Reviewer + Routing"]
    REV -->|"Verified"| HITL["LangGraph HITL Interrupt"]
    REV -->|"Conflict / Exception / Missing"| HITL
    HITL -->|"Staff Approve"| N8N_OUT["n8n Gmail Dispatch (:5678)"]
    HITL -->|"Staff Reject"| N8N_HOLD["n8n Rejection Audit Log"]
    N8N_OUT --> GMAIL["Gmail SMTP -> INBOX IMAP Verify"]
"""


@st.cache_resource
def get_http_client() -> httpx.Client:
    is_local_http = BACKEND_URL.startswith("http://")
    return httpx.Client(timeout=10.0, verify=not is_local_http, trust_env=False)


@st.cache_data(ttl="5s")
def _fetch_health_cached(backend_url: str) -> dict[str, Any]:
    r = get_http_client().get(f"{backend_url}/health", timeout=5.0)
    r.raise_for_status()
    return r.json()


def fetch_health(backend_url: str = BACKEND_URL) -> dict[str, Any]:
    try:
        return _fetch_health_cached(backend_url)
    except Exception as exc:
        _fetch_health_cached.clear()
        return {"status": "offline", "error": str(exc)}


@st.cache_data(ttl="5s")
def _fetch_enquiries_cached(backend_url: str) -> list[dict[str, Any]]:
    r = get_http_client().get(f"{backend_url}/api/enquiries", timeout=6.0)
    r.raise_for_status()
    return r.json()


def fetch_enquiries(backend_url: str = BACKEND_URL) -> list[dict[str, Any]]:
    try:
        return _fetch_enquiries_cached(backend_url)
    except Exception:
        _fetch_enquiries_cached.clear()
        return []


@st.cache_data(ttl="15s")
def _fetch_documents_cached(backend_url: str) -> list[dict[str, Any]]:
    r = get_http_client().get(f"{backend_url}/api/documents", timeout=6.0)
    r.raise_for_status()
    return r.json()


def fetch_documents(backend_url: str = BACKEND_URL) -> list[dict[str, Any]]:
    try:
        return _fetch_documents_cached(backend_url)
    except Exception:
        _fetch_documents_cached.clear()
        return []


@st.cache_data(ttl="30s")
def fetch_document_chunks(source: str, backend_url: str = BACKEND_URL) -> list[dict[str, Any]]:
    try:
        r = get_http_client().get(f"{backend_url}/api/documents/{source}/chunks", timeout=8.0)
        if r.status_code == 200:
            return r.json()
    except Exception:
        pass
    # Fallback cleanly if running UI tests or older backend build without chunk route
    idx_path = ROOT_DIR / "data" / "chroma_db" / "chunks.json"
    if idx_path.exists():
        try:
            chunks = json.loads(idx_path.read_text(encoding="utf-8"))
            matched = [c for c in chunks if c.get("source") == source]
            matched.sort(key=lambda item: (int(item.get("page", 0)), str(item.get("chunk_id", ""))))
            return matched
        except Exception:
            return []
    return []


@st.cache_data(ttl="5s")
def _fetch_n8n_logs_cached(backend_url: str) -> dict[str, Any]:
    r = get_http_client().get(f"{backend_url}/api/n8n/logs", timeout=6.0)
    r.raise_for_status()
    return r.json()


def fetch_n8n_logs(backend_url: str = BACKEND_URL) -> dict[str, Any]:
    try:
        return _fetch_n8n_logs_cached(backend_url)
    except Exception:
        _fetch_n8n_logs_cached.clear()
        return {"intake_logs": [], "outcome_logs": []}


def clear_cached_views() -> None:
    _fetch_health_cached.clear()
    _fetch_enquiries_cached.clear()
    _fetch_n8n_logs_cached.clear()


def submit_enquiry_request(payload: dict[str, Any], via_n8n: bool) -> dict[str, Any]:
    endpoint = f"{BACKEND_URL}/api/enquiries/via-n8n" if via_n8n else f"{BACKEND_URL}/api/enquiries"
    resp = httpx.post(endpoint, json=payload, timeout=240.0, verify=False, trust_env=False)
    resp.raise_for_status()
    data = resp.json()
    if isinstance(data, dict) and "response" in data and "enquiry_id" not in data:
        return data["response"]
    return data


def submit_staff_decision(
    enquiry_id: str,
    decision: str,
    staff_name: str,
    staff_notes: str,
    edited_response: str,
) -> dict[str, Any]:
    resp = httpx.post(
        f"{BACKEND_URL}/api/enquiries/{enquiry_id}/decision",
        json={
            "decision": decision,
            "staff_name": staff_name,
            "staff_notes": staff_notes,
            "edited_response": edited_response,
        },
        timeout=90.0,
        verify=False,
        trust_env=False,
    )
    resp.raise_for_status()
    return resp.json()


def verify_enquiry_imap(enquiry_id: str) -> dict[str, Any]:
    resp = httpx.post(
        f"{BACKEND_URL}/api/enquiries/{enquiry_id}/verify-email",
        timeout=30.0,
        verify=False,
        trust_env=False,
    )
    resp.raise_for_status()
    return resp.json()


def render_status_label(status: str) -> str:
    mapping = {
        "awaiting_human_approval": ":orange-badge[Awaiting staff approval]",
        "approved_dispatched": ":green-badge[Approved & dispatched]",
        "approved_dispatch_failed": ":red-badge[Approved (email send failed)]",
        "rejected_logged": ":red-badge[Rejected & logged]",
        "auto_approved_standard": ":green-badge[Auto-approved]",
    }
    return mapping.get(status, f":blue-badge[{status or 'unknown'}]")


def pretty_status_text(status: str) -> str:
    mapping = {
        "awaiting_human_approval": "Awaiting Staff Approval",
        "approved_dispatched": "Approved & Dispatched",
        "approved_dispatch_failed": "Dispatch Failed",
        "rejected_logged": "Rejected & Logged",
        "auto_approved_standard": "Auto-Approved",
    }
    return mapping.get(status, status or "Unknown")


def case_progress_fraction(case: dict[str, Any]) -> tuple[float, str]:
    status = case.get("workflow_status", "")
    ver = case.get("email_verification") or {}
    if status == "approved_dispatched" and ver.get("verified"):
        return 1.0, "Stage 6/6: Verified in Recipient INBOX via IMAP"
    if status == "approved_dispatched":
        return 0.85, "Stage 5/6: Staff Approved & Dispatched via n8n SMTP"
    if status == "approved_dispatch_failed":
        return 0.72, "Stage 5/6 Alert: Staff Approved, n8n/SMTP Dispatch Error"
    if status == "rejected_logged":
        return 0.85, "Stage 5/6: Rejected by Staff & Logged (No Email Sent)"
    if status == "awaiting_human_approval":
        return 0.60, "Stage 4/6: Paused at LangGraph HITL Gate for Staff Approval"
    return 0.35, "Stage 2/6: Multi-Agent Analysis in Progress"


def extract_case_metrics(cases: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(cases)
    pending = sum(1 for c in cases if c.get("workflow_status") == "awaiting_human_approval")
    approved = sum(1 for c in cases if c.get("workflow_status") == "approved_dispatched")
    rejected = sum(1 for c in cases if c.get("workflow_status") == "rejected_logged")
    failed = sum(1 for c in cases if c.get("workflow_status") == "approved_dispatch_failed")
    conflicts_unresolved = sum(
        1
        for c in cases
        if any(not cf.get("is_resolved", True) for cf in (c.get("conflicts_detected") or []))
    )
    conflicts_resolved = sum(
        1
        for c in cases
        if (c.get("conflicts_detected") or [])
        and all(cf.get("is_resolved", False) for cf in (c.get("conflicts_detected") or []))
    )
    missing_evidence = sum(
        1 for c in cases if not (c.get("citations") or []) and c.get("route_category") == "escalate_conflict_or_missing"
    )
    imap_verified = sum(1 for c in cases if (c.get("email_verification") or {}).get("verified"))

    latencies: list[float] = []
    latency_points: list[dict[str, Any]] = []
    cat_counts: dict[str, dict[str, int]] = {}
    route_counts: dict[str, int] = {}

    for c in reversed(cases):  # chronological oldest -> newest for trend sparklines
        lat = float(((c.get("a2a_exchange") or {}).get("latency_ms")) or 0.0)
        if lat > 0:
            latencies.append(round(lat, 1))
            latency_points.append(
                {
                    "id": c.get("enquiry_id", "")[-6:],
                    "full_id": c.get("enquiry_id", ""),
                    "latency_ms": round(lat, 1),
                    "category": (c.get("category") or "general").replace("_", " ").title(),
                }
            )
        cat = (c.get("category") or "uncategorized").replace("_", " ").title()
        bucket = cat_counts.setdefault(cat, {"verified": 0, "escalated": 0})
        if c.get("route_category") == "standard_verified":
            bucket["verified"] += 1
        else:
            bucket["escalated"] += 1

        rt = (c.get("route_category") or "unknown").replace("_", " ").title()
        route_counts[rt] = route_counts.get(rt, 0) + 1

    avg_latency = round(sum(latencies) / len(latencies), 1) if latencies else 0.0
    decided = approved + rejected + failed
    approval_rate = round((approved / decided) * 100.0, 1) if decided else 0.0

    # Cumulative trend arrays for crisp metric sparklines
    spark_total = list(range(1, min(total, 12) + 1)) if total else []
    spark_lat = latencies[-12:] if latencies else []

    return {
        "total": total,
        "pending": pending,
        "approved": approved,
        "rejected": rejected,
        "failed": failed,
        "decided": decided,
        "approval_rate": approval_rate,
        "conflicts_unresolved": conflicts_unresolved,
        "conflicts_resolved": conflicts_resolved,
        "missing_evidence": missing_evidence,
        "imap_verified": imap_verified,
        "avg_latency": avg_latency,
        "latencies": latencies,
        "latency_points": latency_points,
        "category_counts": cat_counts,
        "route_counts": route_counts,
        "spark_total": spark_total,
        "spark_lat": spark_lat,
    }


def export_cases_csv(cases: list[dict[str, Any]]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "enquiry_id",
            "student_name",
            "student_email",
            "category",
            "route_category",
            "workflow_status",
            "human_decision",
            "staff_reviewer",
            "citations_count",
            "conflicts_count",
            "a2a_task_id",
            "a2a_latency_ms",
            "imap_verified",
            "query",
        ]
    )
    for c in cases:
        a2a = c.get("a2a_exchange") or {}
        ver = c.get("email_verification") or {}
        writer.writerow(
            [
                c.get("enquiry_id", ""),
                c.get("student_name", ""),
                c.get("student_email", ""),
                c.get("category", ""),
                c.get("route_category", ""),
                c.get("workflow_status", ""),
                c.get("human_decision", ""),
                c.get("staff_reviewer", ""),
                len(c.get("citations") or []),
                len(c.get("conflicts_detected") or []),
                a2a.get("task_id", ""),
                a2a.get("latency_ms", ""),
                bool(ver.get("verified")),
                c.get("query", ""),
            ]
        )
    return buf.getvalue()


def export_case_markdown(case: dict[str, Any]) -> str:
    a2a = case.get("a2a_exchange") or {}
    cits = case.get("citations") or []
    confs = case.get("conflicts_detected") or []
    ver = case.get("email_verification") or {}
    lines = [
        f"# Campus Helpdesk Case Report: {case.get('enquiry_id', '')}",
        "",
        f"- **Student:** {case.get('student_name', '')} (`{case.get('student_email', '')}`)",
        f"- **Category:** {case.get('category', '')} | **Route:** `{case.get('route_category', '')}`",
        f"- **Workflow Status:** `{case.get('workflow_status', '')}`",
        f"- **A2A Task ID:** `{a2a.get('task_id', '')}` (`{a2a.get('latency_ms', '')} ms`)",
        "",
        "## Student Query",
        case.get("query", ""),
        "",
        "## Policy Response",
        case.get("final_response") or case.get("draft_response") or "",
        "",
        "## Citations",
    ]
    if cits:
        for c in cits:
            lines.append(f"- `{c.get('source')}` (Page {c.get('page')}, {c.get('section')})")
    else:
        lines.append("- None (escalated missing evidence)")
    lines.extend(["", "## Circular Conflicts & Amendments"])
    if confs:
        for cf in confs:
            lines.append(
                f"- **{cf.get('topic')}** (resolved={cf.get('is_resolved')}): {cf.get('summary')}"
            )
    else:
        lines.append("- None")
    lines.extend(
        [
            "",
            "## Email & IMAP Receipt Verification",
            f"- **Verified in INBOX:** `{ver.get('verified', False)}`",
            f"- **Message-ID:** `{ver.get('message_id', 'N/A')}` | **IMAP UID:** `{ver.get('uid', 'N/A')}`",
        ]
    )
    return "\n".join(lines)


@st.dialog("Multi-agent architecture & tool integration", width="large")
def render_architecture_dialog() -> None:
    st.caption(
        "End-to-end orchestration connecting CrewAI agents, Hybrid RAG, separate-process A2A protocol, "
        "LangGraph HITL checkpoints, n8n webhooks, and real Gmail SMTP/IMAP verification."
    )
    st.mermaid_chart(
        ARCHITECTURE_MERMAID,
        alt="Architecture diagram showing n8n webhook intake, CrewAI Enquiry and Reviewer agents, separate-process A2A Policy Specialist, LangGraph HITL checkpoint, and Gmail SMTP/IMAP delivery.",
    )
    with st.grid(3):
        with st.container(border=True):
            st.markdown("**:blue[:material/smart_toy:] 3 Distinct Agents**")
            st.caption(
                "1) Enquiry Agent (CrewAI)\n"
                "2) Policy Specialist (CrewAI over A2A `:8001`)\n"
                "3) Response Reviewer (CrewAI + LangGraph)"
            )
        with st.container(border=True):
            st.markdown("**:orange[:material/rule:] Conflict & Safety Gate**")
            st.caption(
                "Resolves newer circular amendments chronologically while escalating inter-office "
                "conflicts (`COE` vs `DA`), exceptions, and missing policies."
            )
        with st.container(border=True):
            st.markdown("**:green[:material/mark_email_read:] Real n8n + IMAP Proof**")
            st.caption(
                "Logs intakes and decisions in JSONL, sends approved output via Gmail SMTP, "
                "and confirms physical arrival via `imaplib.IMAP4_SSL`."
            )


@st.dialog("Enquiry lifecycle & audit inspector", width="large", position="right")
def render_case_drawer(case: dict[str, Any]) -> None:
    from src.ui.visuals import render_stage_stepper_circles

    enq_id = case.get("enquiry_id", "")
    frac, stage_label = case_progress_fraction(case)
    st.markdown(f"### `{enq_id}` &nbsp; {render_status_label(case.get('workflow_status', ''))}")
    st.caption(f"**{case.get('student_name', '')}** · `{case.get('student_email', '')}` · Category `{case.get('category', '')}`")
    render_stage_stepper_circles(case)
    st.progress(frac, text=stage_label)

    st.markdown(f"**Question:** {case.get('query', '')}")
    if case.get("escalation_reasons"):
        st.warning("\n".join(f"- {r}" for r in case["escalation_reasons"]), title="Escalation triggers")

    st.text_area(
        "Recorded response",
        value=case.get("final_response") or case.get("draft_response") or "",
        height=170,
        disabled=True,
        key=f"drawer_resp_{enq_id}",
    )

    cits = case.get("citations") or []
    if cits:
        st.markdown("**Policy citations**")
        for c in cits:
            st.markdown(f"- `{c.get('source')}` · Page `{c.get('page')}` · *{c.get('section')}*")

    ver = case.get("email_verification") or {}
    if ver.get("verified"):
        st.success(
            f"IMAP `INBOX` verified · UID `{ver.get('uid')}` · `{ver.get('message_id')}`",
            title="Delivery confirmed",
        )
    elif case.get("workflow_status") == "approved_dispatched":
        if st.button("Verify IMAP inbox receipt now", key=f"drawer_imap_{enq_id}", type="primary", icon=":material/mark_email_read:"):
            with st.spinner("Querying IMAP SSL INBOX..."):
                try:
                    result = verify_enquiry_imap(enq_id)
                    clear_cached_views()
                    if result.get("verified"):
                        st.success(
                            f"IMAP INBOX confirmed · UID `{result.get('uid')}` · `{result.get('message_id')}`",
                            title="Delivery verified",
                        )
                    else:
                        st.warning(result.get("error", "Not found in INBOX yet."), title="IMAP check")
                except Exception as exc:
                    st.error(f"IMAP verification failed: {exc}", title="IMAP error")

    with st.container(horizontal=True):
        st.download_button(
            "Download Markdown report",
            data=export_case_markdown(case),
            file_name=f"{enq_id}_report.md",
            mime="text/markdown",
            icon=":material/download:",
            key=f"drawer_dl_md_{enq_id}",
        )
        if st.button("Open in HITL workbench", key=f"drawer_hitl_{enq_id}", icon=":material/open_in_new:"):
            st.session_state["selected_enquiry_id"] = enq_id
            st.switch_page("pages/hitl_review.py")
