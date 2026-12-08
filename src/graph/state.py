"""Shared LangGraph workflow state definition for the Campus Helpdesk MAS."""

from __future__ import annotations

from typing import Any, TypedDict


class CampusWorkflowState(TypedDict, total=False):
    # Intake metadata
    enquiry_id: str
    thread_id: str
    student_name: str
    student_email: str
    query: str
    source_channel: str
    created_at: str

    # Agent 1 (CrewAI Enquiry Agent + RAG)
    category: str
    enquiry_analysis: dict[str, Any]
    retrieved_passages: list[dict[str, Any]]

    # Agent 2 (Separate-Process A2A Policy Specialist)
    a2a_exchange: dict[str, Any]
    specialist_analysis: dict[str, Any]
    conflicts_detected: list[dict[str, Any]]
    missing_evidence: bool
    is_exceptional_case: bool
    citations: list[dict[str, Any]]

    # Agent 3 (CrewAI Response Reviewer)
    reviewer_report: dict[str, Any]
    route_category: str
    needs_human_approval: bool
    escalation_reasons: list[str]
    draft_response: str

    # Human-in-the-Loop (Staff Review)
    workflow_status: str
    human_decision: str
    staff_reviewer: str
    staff_notes: str
    final_response: str

    # n8n & Email Verification
    n8n_intake_result: dict[str, Any]
    n8n_dispatch_result: dict[str, Any]
    email_verification: dict[str, Any]

    # Execution Trace
    trace_events: list[dict[str, Any]]
