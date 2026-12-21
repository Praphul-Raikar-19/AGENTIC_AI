"""LangGraph StateGraph orchestrating Enquiry, A2A Specialist, Reviewer, HITL, and n8n."""

from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from src.a2a_client.client import consult_policy_specialist_a2a
from src.agents.crew_agents import run_enquiry_agent, run_response_reviewer_agent
from src.config import get_settings
from src.graph.state import CampusWorkflowState
from src.graph.store import get_case_state, save_case_state
from src.integrations.n8n_client import notify_n8n_staff_decision
from src.models import RetrievedPassage, SpecialistAnalysis


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _trace(state: CampusWorkflowState, node: str, summary: str, details: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    events = list(state.get("trace_events") or [])
    events.append(
        {
            "timestamp": _now_iso(),
            "node": node,
            "summary": summary,
            "details": details or {},
        }
    )
    return events


def enquiry_node(state: CampusWorkflowState) -> dict[str, Any]:
    """Node 1: CrewAI Enquiry Agent classifies intent and performs initial RAG search."""
    res = run_enquiry_agent(
        query=state["query"],
        student_name=state.get("student_name", "Student"),
    )
    passages_dicts = [p.model_dump() for p in res["passages"]]
    enquiry_meta = {
        "category": res["category"],
        "intent_summary": res["intent_summary"],
        "exception_requested": res["exception_requested"],
        "specialist_brief": res["specialist_brief"],
        "raw_agent_output": res["raw_agent_output"],
    }
    return {
        "category": res["category"],
        "enquiry_analysis": enquiry_meta,
        "retrieved_passages": passages_dicts,
        "workflow_status": "enquiry_triaged",
        "trace_events": _trace(
            state,
            "enquiry_node",
            f"CrewAI Enquiry Agent classified topic='{res['category']}', retrieved {len(passages_dicts)} passage(s).",
            {"category": res["category"], "retrieved_count": len(passages_dicts)},
        ),
    }


def a2a_specialist_node(state: CampusWorkflowState) -> dict[str, Any]:
    """Node 2: Consult separate-process Policy Specialist over real A2A JSON-RPC protocol."""
    candidate_passages = [
        RetrievedPassage(**p) for p in (state.get("retrieved_passages") or [])
    ]
    brief_query = state["query"]
    specialist, exchange = consult_policy_specialist_a2a(
        query=brief_query,
        category=state.get("category", "general"),
        candidate_passages=candidate_passages,
    )
    return {
        "a2a_exchange": exchange.model_dump(),
        "specialist_analysis": specialist.model_dump(),
        "conflicts_detected": [c.model_dump() for c in specialist.conflicts_detected],
        "missing_evidence": specialist.missing_evidence,
        "is_exceptional_case": specialist.is_exceptional_case,
        "citations": [c.model_dump() for c in specialist.citations],
        "workflow_status": "specialist_consulted_a2a",
        "trace_events": _trace(
            state,
            "a2a_specialist_node",
            (
                f"A2A call to {exchange.agent_card_name} (task={exchange.task_id}) returned "
                f"status='{specialist.policy_status}' in {exchange.latency_ms}ms."
            ),
            {
                "task_id": exchange.task_id,
                "policy_status": specialist.policy_status,
                "conflicts_count": len(specialist.conflicts_detected),
                "citations_count": len(specialist.citations),
                "latency_ms": exchange.latency_ms,
            },
        ),
    }


def reviewer_node(state: CampusWorkflowState) -> dict[str, Any]:
    """Node 3: CrewAI Response Reviewer audits grounding, citations, conflicts, and HITL flags."""
    specialist = SpecialistAnalysis(**state["specialist_analysis"])
    review = run_response_reviewer_agent(
        query=state["query"],
        student_name=state.get("student_name", "Student"),
        enquiry_analysis=state.get("enquiry_analysis") or {},
        specialist=specialist,
    )
    return {
        "reviewer_report": {
            "review_passed": review["review_passed"],
            "review_notes": review["review_notes"],
            "raw_agent_output": review["raw_agent_output"],
        },
        "route_category": review["route_category"],
        "needs_human_approval": review["needs_escalation"],
        "escalation_reasons": review["escalation_reasons"],
        "draft_response": review["draft_response"],
        "workflow_status": "reviewed",
        "trace_events": _trace(
            state,
            "reviewer_node",
            (
                f"CrewAI Response Reviewer routed to '{review['route_category']}' "
                f"(escalation_flags={len(review['escalation_reasons'])})."
            ),
            {
                "route_category": review["route_category"],
                "escalation_reasons": review["escalation_reasons"],
            },
        ),
    }


def route_after_review(state: CampusWorkflowState) -> str:
    return state.get("route_category") or "escalate_conflict_or_missing"


def escalate_triage_node(state: CampusWorkflowState) -> dict[str, Any]:
    """Node 4a: Mandatory escalation branch for unresolved circular conflicts or missing evidence."""
    return {
        "workflow_status": "awaiting_human_approval",
        "needs_human_approval": True,
        "trace_events": _trace(
            state,
            "escalate_triage_node",
            "Escalated to Campus Staff due to unresolved circular conflict or missing evidence.",
            {"reasons": state.get("escalation_reasons", [])},
        ),
    }


def exceptional_triage_node(state: CampusWorkflowState) -> dict[str, Any]:
    """Node 4b: Mandatory escalation branch for exceptional petitions (condonation/waiver/refund)."""
    return {
        "workflow_status": "awaiting_human_approval",
        "needs_human_approval": True,
        "trace_events": _trace(
            state,
            "exceptional_triage_node",
            "Escalated to Campus Staff because request requires exceptional policy waiver/approval.",
            {"reasons": state.get("escalation_reasons", [])},
        ),
    }


def standard_prepare_node(state: CampusWorkflowState) -> dict[str, Any]:
    """Node 4c: Standard grounded branch (auto-dispatches if configured, else staff sign-off)."""
    settings = get_settings()
    if settings.auto_send_standard_cases:
        return {
            "workflow_status": "auto_approved_standard",
            "human_decision": "approved",
            "staff_reviewer": "Auto-Approved (Standard Grounded Policy)",
            "staff_notes": "Standard policy match verified with citations; AUTO_SEND_STANDARD_CASES=true.",
            "final_response": state.get("draft_response", ""),
            "trace_events": _trace(
                state,
                "standard_prepare_node",
                "Standard verified response auto-routed for n8n dispatch.",
            ),
        }
    return {
        "workflow_status": "awaiting_human_approval",
        "trace_events": _trace(
            state,
            "standard_prepare_node",
            "Standard verified response queued for quick staff approval before email dispatch.",
        ),
    }


def route_standard_dispatch(state: CampusWorkflowState) -> str:
    settings = get_settings()
    if settings.auto_send_standard_cases:
        return "n8n_dispatch_approved_node"
    return "human_approval_node"


def human_approval_node(state: CampusWorkflowState) -> dict[str, Any]:
    """Node 5: LangGraph HITL interrupt waiting for staff approve/edit/reject decision."""
    payload = {
        "enquiry_id": state["enquiry_id"],
        "student_name": state.get("student_name", ""),
        "student_email": state.get("student_email", ""),
        "query": state["query"],
        "route_category": state.get("route_category", ""),
        "escalation_reasons": state.get("escalation_reasons", []),
        "conflicts_detected": state.get("conflicts_detected", []),
        "citations": state.get("citations", []),
        "draft_response": state.get("draft_response", ""),
    }
    staff_input = interrupt(payload)

    decision = str(staff_input.get("decision", "rejected")).strip().lower()
    staff_name = str(staff_input.get("staff_name") or "Campus Staff Reviewer").strip()
    staff_notes = str(staff_input.get("staff_notes") or "").strip()
    edited_response = staff_input.get("edited_response")
    final_response = (
        str(edited_response).strip()
        if edited_response and str(edited_response).strip()
        else state.get("draft_response", "")
    )

    return {
        "human_decision": decision,
        "staff_reviewer": staff_name,
        "staff_notes": staff_notes,
        "final_response": final_response,
        "workflow_status": f"human_{decision}",
        "trace_events": _trace(
            state,
            "human_approval_node",
            f"Staff '{staff_name}' recorded decision='{decision}'.",
            {"decision": decision, "staff_name": staff_name, "staff_notes": staff_notes},
        ),
    }


def route_after_human(state: CampusWorkflowState) -> str:
    if state.get("human_decision") == "approved":
        return "n8n_dispatch_approved_node"
    return "n8n_log_rejected_node"


def _build_n8n_decision_payload(state: CampusWorkflowState, decision: str) -> dict[str, Any]:
    settings = get_settings()
    return {
        "enquiry_id": state["enquiry_id"],
        "thread_id": state["thread_id"],
        "student_name": state.get("student_name", ""),
        "student_email": state.get("student_email", ""),
        "sender_email": settings.gmail_user or state.get("student_email", ""),
        "query": state.get("query", ""),
        "category": state.get("category", ""),
        "route_category": state.get("route_category", ""),
        "human_decision": decision,
        "staff_reviewer": state.get("staff_reviewer", ""),
        "staff_notes": state.get("staff_notes", ""),
        "final_response": state.get("final_response", state.get("draft_response", "")),
        "citations": state.get("citations", []),
        "conflicts_detected": state.get("conflicts_detected", []),
        "escalation_reasons": state.get("escalation_reasons", []),
        "email_subject": f"Northbridge Campus Helpdesk Response [{state['enquiry_id']}]",
        "timestamp": _now_iso(),
    }


def n8n_dispatch_approved_node(state: CampusWorkflowState) -> dict[str, Any]:
    """Node 6a: Notify n8n webhook to log approved outcome and send real email via SMTP."""
    payload = _build_n8n_decision_payload(state, "approved")
    n8n_res = notify_n8n_staff_decision(payload)
    resp_body = n8n_res.get("response") if isinstance(n8n_res.get("response"), dict) else {}
    email_sent = bool(n8n_res.get("ok")) and bool(resp_body.get("email_sent", True))
    status = "approved_dispatched" if email_sent else "approved_dispatch_failed"
    return {
        "n8n_dispatch_result": n8n_res,
        "workflow_status": status,
        "trace_events": _trace(
            state,
            "n8n_dispatch_approved_node",
            (
                f"Triggered n8n decision webhook for approved email dispatch "
                f"(ok={n8n_res.get('ok')}, email_sent={email_sent})."
            ),
            n8n_res,
        ),
    }


def n8n_log_rejected_node(state: CampusWorkflowState) -> dict[str, Any]:
    """Node 6b: Notify n8n webhook to log staff rejection without sending approved policy email."""
    payload = _build_n8n_decision_payload(state, "rejected")
    n8n_res = notify_n8n_staff_decision(payload)
    return {
        "n8n_dispatch_result": n8n_res,
        "workflow_status": "rejected_logged",
        "trace_events": _trace(
            state,
            "n8n_log_rejected_node",
            f"Triggered n8n decision webhook to log staff rejection (ok={n8n_res.get('ok')}).",
            n8n_res,
        ),
    }


def _create_checkpointer():
    settings = get_settings()
    try:
        from langgraph.checkpoint.sqlite import SqliteSaver

        conn = sqlite3.connect(
            str(settings.checkpoint_db_path),
            check_same_thread=False,
        )
        return SqliteSaver(conn)
    except Exception:
        return MemorySaver()


_CHECKPOINTER = _create_checkpointer()


def build_campus_graph():
    builder = StateGraph(CampusWorkflowState)
    builder.add_node("enquiry_node", enquiry_node)
    builder.add_node("a2a_specialist_node", a2a_specialist_node)
    builder.add_node("reviewer_node", reviewer_node)
    builder.add_node("escalate_triage_node", escalate_triage_node)
    builder.add_node("exceptional_triage_node", exceptional_triage_node)
    builder.add_node("standard_prepare_node", standard_prepare_node)
    builder.add_node("human_approval_node", human_approval_node)
    builder.add_node("n8n_dispatch_approved_node", n8n_dispatch_approved_node)
    builder.add_node("n8n_log_rejected_node", n8n_log_rejected_node)

    builder.add_edge(START, "enquiry_node")
    builder.add_edge("enquiry_node", "a2a_specialist_node")
    builder.add_edge("a2a_specialist_node", "reviewer_node")

    builder.add_conditional_edges(
        "reviewer_node",
        route_after_review,
        {
            "escalate_conflict_or_missing": "escalate_triage_node",
            "escalate_exceptional": "exceptional_triage_node",
            "standard_verified": "standard_prepare_node",
        },
    )
    builder.add_edge("escalate_triage_node", "human_approval_node")
    builder.add_edge("exceptional_triage_node", "human_approval_node")
    builder.add_conditional_edges(
        "standard_prepare_node",
        route_standard_dispatch,
        {
            "n8n_dispatch_approved_node": "n8n_dispatch_approved_node",
            "human_approval_node": "human_approval_node",
        },
    )
    builder.add_conditional_edges(
        "human_approval_node",
        route_after_human,
        {
            "n8n_dispatch_approved_node": "n8n_dispatch_approved_node",
            "n8n_log_rejected_node": "n8n_log_rejected_node",
        },
    )
    builder.add_edge("n8n_dispatch_approved_node", END)
    builder.add_edge("n8n_log_rejected_node", END)

    return builder.compile(checkpointer=_CHECKPOINTER)


_GRAPH = build_campus_graph()


def start_enquiry_workflow(
    student_name: str,
    student_email: str,
    query: str,
    source_channel: str = "direct",
    enquiry_id: str | None = None,
) -> dict[str, Any]:
    """Execute LangGraph workflow up to END or HITL interrupt and persist state."""
    enq_id = enquiry_id or f"ENQ-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    thread_id = enq_id
    initial_state: CampusWorkflowState = {
        "enquiry_id": enq_id,
        "thread_id": thread_id,
        "student_name": student_name,
        "student_email": student_email,
        "query": query,
        "source_channel": source_channel,
        "created_at": _now_iso(),
        "workflow_status": "processing",
        "trace_events": [
            {
                "timestamp": _now_iso(),
                "node": "intake",
                "summary": f"Enquiry received from channel '{source_channel}'.",
                "details": {"enquiry_id": enq_id},
            }
        ],
    }
    config = {"configurable": {"thread_id": thread_id}}
    result = _GRAPH.invoke(initial_state, config=config)

    # Check if paused at interrupt
    snapshot = _GRAPH.get_state(config)
    merged = dict(snapshot.values) if snapshot and snapshot.values else dict(result)
    if snapshot and snapshot.next:
        merged["workflow_status"] = "awaiting_human_approval"
    save_case_state(merged)
    return merged


def resume_enquiry_workflow(
    enquiry_id: str,
    decision: str,
    staff_name: str,
    staff_notes: str = "",
    edited_response: str | None = None,
) -> dict[str, Any]:
    """Resume a paused HITL LangGraph checkpoint with staff approve/reject decision."""
    existing = get_case_state(enquiry_id)
    if not existing:
        raise KeyError(f"Enquiry '{enquiry_id}' not found.")

    config = {"configurable": {"thread_id": existing["thread_id"]}}
    resume_payload = {
        "decision": decision,
        "staff_name": staff_name,
        "staff_notes": staff_notes,
        "edited_response": edited_response,
    }
    snapshot = _GRAPH.get_state(config)

    if snapshot and snapshot.next:
        result = _GRAPH.invoke(Command(resume=resume_payload), config=config)
        merged = dict(result)
    else:
        # Fallback if process restarted while using MemorySaver in restricted sandbox
        updated = dict(existing)
        updated["human_decision"] = decision
        updated["staff_reviewer"] = staff_name
        updated["staff_notes"] = staff_notes
        updated["final_response"] = (
            edited_response.strip()
            if edited_response and edited_response.strip()
            else existing.get("draft_response", "")
        )
        if decision == "approved":
            dispatch = n8n_dispatch_approved_node(updated)
        else:
            dispatch = n8n_log_rejected_node(updated)
        updated.update(dispatch)
        merged = updated

    save_case_state(merged)
    return merged
