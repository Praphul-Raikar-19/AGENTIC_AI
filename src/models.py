"""Shared Pydantic domain schemas for API, RAG, A2A, CrewAI, and LangGraph."""

from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class RetrievedPassage(BaseModel):
    chunk_id: str
    source: str
    doc_code: str = ""
    issued_by: str = ""
    effective_date: str = ""
    page: int
    section: str
    content: str
    score: float = 0.0


class Citation(BaseModel):
    source: str
    page: int
    section: str
    quote: str = ""


class ConflictItem(BaseModel):
    conflict_type: Literal[
        "superseded_amendment",
        "unresolved_inter_office_conflict",
        "policy_ambiguity",
    ]
    topic: str
    doc_a: str
    doc_b: str
    summary: str
    is_resolved: bool = False
    resolution_note: str = ""


class EnquiryInput(BaseModel):
    student_name: str = Field(default="Aarav Sharma", min_length=1)
    student_email: str = Field(..., min_length=3)
    query: str = Field(..., min_length=5)
    source_channel: str = Field(default="direct")
    enquiry_id: str | None = None


class SpecialistAnalysis(BaseModel):
    policy_status: Literal[
        "clear_policy",
        "resolved_with_amendment",
        "unresolved_conflict",
        "exceptional_case",
        "missing_evidence",
    ]
    specialist_summary: str
    recommended_answer: str
    conflicts_detected: list[ConflictItem] = Field(default_factory=list)
    missing_evidence: bool = False
    missing_evidence_reason: str = ""
    is_exceptional_case: bool = False
    exceptional_case_reason: str = ""
    citations: list[Citation] = Field(default_factory=list)


class A2AExchangeRecord(BaseModel):
    endpoint: str
    agent_card_name: str = ""
    agent_card_url: str = ""
    agent_card_raw: dict[str, Any] = Field(default_factory=dict)
    task_id: str = ""
    context_id: str = ""
    status: str = ""
    request_payload: dict[str, Any] = Field(default_factory=dict)
    response_payload: dict[str, Any] = Field(default_factory=dict)
    latency_ms: float = 0.0


class StaffDecisionRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    staff_name: str = Field(default="Dr. Meera Kulkarni (Academic Staff)", min_length=2)
    staff_notes: str = Field(default="")
    edited_response: str | None = None


class EmailVerificationResult(BaseModel):
    verified: bool
    mailbox: str = "INBOX"
    enquiry_id: str
    subject: str = ""
    message_id: str = ""
    from_addr: str = ""
    to_addr: str = ""
    date_header: str = ""
    uid: str = ""
    body_preview: str = ""
    error: str = ""
