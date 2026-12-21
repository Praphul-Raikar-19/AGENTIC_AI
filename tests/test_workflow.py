"""Integration and unit tests for RAG citations, conflict handling, A2A, and LangGraph HITL."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from src.a2a_specialist.agent import _detect_policy_conflicts_and_flags
from src.models import Citation, ConflictItem, RetrievedPassage, SpecialistAnalysis
from src.rag.ingestion import parse_pdf_to_section_chunks
from src.rag.retriever import CampusRetriever


def test_pdf_chunking_preserves_pages_and_sections():
    handbook = Path("data/documents/Academic_Regulations_Handbook_2025.pdf")
    assert handbook.exists(), "Sample PDFs must exist"
    chunks = parse_pdf_to_section_chunks(handbook)
    assert len(chunks) == 12
    assert {c["page"] for c in chunks} == {1, 2, 3, 4}
    assert any("Section 1.2 Medical Condonation Policy" in c["section"] for c in chunks)
    assert any("Section 4.1 Library Borrowing Entitlement" in c["section"] for c in chunks)


def test_rag_retrieves_both_handbook_and_superseding_library_circular():
    retriever = CampusRetriever()
    hits = retriever.retrieve(
        "How many books can an undergraduate student borrow and what is the overdue fine?",
        top_k=6,
        min_score=0.40,
    )
    sources = {h.source for h in hits}
    assert "Academic_Regulations_Handbook_2025.pdf" in sources
    assert "Circular_Library_Update_2026_01.pdf" in sources
    assert all(h.page >= 1 and h.section for h in hits)


def test_rag_returns_empty_for_missing_evidence_query():
    retriever = CampusRetriever()
    hits = retriever.retrieve(
        "Are students allowed to keep pets in campus hostel rooms?",
        top_k=6,
        min_score=0.45,
    )
    assert hits == []


def test_conflict_detector_flags_unresolved_inter_office_exam_conflict():
    passages = [
        RetrievedPassage(
            chunk_id="c1",
            source="Circular_Exam_Controller_2026_03.pdf",
            doc_code="CIRCULAR COE/2026/03",
            issued_by="Controller of Examinations",
            effective_date="2026-03-05",
            page=1,
            section="Section 2 Maximum Supplementary Papers Allowed",
            content="Max 2 supplementary papers, INR 1500 late fee, no waivers.",
            score=0.75,
        ),
        RetrievedPassage(
            chunk_id="c2",
            source="Circular_Dean_Academics_2026_03B.pdf",
            doc_code="CIRCULAR DA/2026/03B",
            issued_by="Office of the Dean of Academics",
            effective_date="2026-03-08",
            page=1,
            section="Section 1 Accredited Internship & Competition Examination Concessions",
            content="Up to 4 supplementary papers and 100% late fee waiver for internship duty.",
            score=0.82,
        ),
    ]
    flags = _detect_policy_conflicts_and_flags(
        "I missed exam registration due to an internship and have 3 backlog papers.",
        passages,
    )
    assert not flags["missing_evidence"]
    unresolved = [c for c in flags["conflicts"] if not c.is_resolved]
    assert len(unresolved) == 1
    assert unresolved[0].conflict_type == "unresolved_inter_office_conflict"


def test_conflict_detector_resolves_temporal_library_amendment():
    passages = [
        RetrievedPassage(
            chunk_id="l1",
            source="Academic_Regulations_Handbook_2025.pdf",
            doc_code="HANDBOOK-2025",
            issued_by="Academic Council",
            effective_date="2025-08-01",
            page=4,
            section="Section 4.1 Library Borrowing Entitlement",
            content="UG 4 books for 14 days.",
            score=0.80,
        ),
        RetrievedPassage(
            chunk_id="l2",
            source="Circular_Library_Update_2026_01.pdf",
            doc_code="CIRCULAR LIB/2026/01",
            issued_by="Chief Librarian",
            effective_date="2026-01-18",
            page=1,
            section="Section 1 Expanded Borrowing Limits",
            content="Supersedes Handbook 4.1: UG 6 books for 14 days.",
            score=0.85,
        ),
    ]
    flags = _detect_policy_conflicts_and_flags(
        "How many books can an undergraduate student borrow?",
        passages,
    )
    assert len(flags["conflicts"]) == 1
    assert flags["conflicts"][0].is_resolved is True
    assert flags["conflicts"][0].conflict_type == "superseded_amendment"


def test_langgraph_hitl_pause_and_approve_reject_routing(tmp_path):
    import sqlite3
    from langgraph.checkpoint.sqlite import SqliteSaver
    from src.a2a_client.client import A2AExchangeRecord
    from src.graph import workflow

    fake_specialist = SpecialistAnalysis(
        policy_status="unresolved_conflict",
        specialist_summary="Conflicting circulars COE/2026/03 vs DA/2026/03B.",
        recommended_answer="Both circulars apply differently; escalated for staff ruling.",
        conflicts_detected=[
            ConflictItem(
                conflict_type="unresolved_inter_office_conflict",
                topic="Supplementary Cap & Late Fee Waiver",
                doc_a="Circular_Exam_Controller_2026_03.pdf",
                doc_b="Circular_Dean_Academics_2026_03B.pdf",
                summary="2 papers & INR 1500 vs 4 papers & waiver.",
                is_resolved=False,
                resolution_note="Staff adjudication needed.",
            )
        ],
        missing_evidence=False,
        is_exceptional_case=True,
        exceptional_case_reason="Internship waiver petition.",
        citations=[
            Citation(
                source="Circular_Dean_Academics_2026_03B.pdf",
                page=1,
                section="Section 1 Accredited Internship & Competition Examination Concessions",
                quote="100% waiver and up to 4 supplementary papers.",
            )
        ],
    )
    fake_exchange = A2AExchangeRecord(
        endpoint="http://127.0.0.1:8001",
        agent_card_name="Campus Policy Specialist Agent",
        task_id="test-task-1",
        context_id="test-ctx-1",
        status="TASK_STATE_COMPLETED",
        latency_ms=12.5,
    )
    fake_enquiry = {
        "category": "examinations",
        "intent_summary": "Internship supplementary exam waiver enquiry",
        "exception_requested": True,
        "specialist_brief": "Check COE vs DA circulars",
        "passages": [],
        "raw_agent_output": "{}",
    }
    fake_review = {
        "review_passed": False,
        "review_notes": "Escalated for staff approval.",
        "draft_response": "Draft pending staff approval [Circular_Dean_Academics_2026_03B.pdf, Page 1, Section 1].",
        "needs_escalation": True,
        "escalation_reasons": ["Unresolved Circular Conflict"],
        "route_category": "escalate_conflict_or_missing",
        "raw_agent_output": "{}",
    }

    orig_checkpointer = workflow._CHECKPOINTER
    orig_graph = workflow._GRAPH
    test_conn = sqlite3.connect(str(tmp_path / "test_checkpoints.sqlite"), check_same_thread=False)
    workflow._CHECKPOINTER = SqliteSaver(test_conn)
    workflow._GRAPH = workflow.build_campus_graph()
    test_cases_db = tmp_path / "test_cases.sqlite"

    with (
        patch("src.graph.store._cases_db_path", return_value=test_cases_db),
        patch("src.graph.workflow.run_enquiry_agent", return_value=fake_enquiry),
        patch("src.graph.workflow.consult_policy_specialist_a2a", return_value=(fake_specialist, fake_exchange)),
        patch("src.graph.workflow.run_response_reviewer_agent", return_value=fake_review),
        patch("src.graph.workflow.notify_n8n_staff_decision", return_value={"ok": True, "status_code": 200}),
    ):
        try:
            state = workflow.start_enquiry_workflow(
                student_name="Test Student",
                student_email="test@example.com",
                query="Can I get an internship supplementary exam waiver for 3 papers?",
                enquiry_id="ENQ-TEST-APPROVE",
            )
            assert state["workflow_status"] == "awaiting_human_approval"
            assert state["route_category"] == "escalate_conflict_or_missing"

            approved = workflow.resume_enquiry_workflow(
                enquiry_id="ENQ-TEST-APPROVE",
                decision="approved",
                staff_name="Dean Staff",
                staff_notes="Approved per DA/2026/03B.",
            )
            assert approved["workflow_status"] == "approved_dispatched"
            assert approved["human_decision"] == "approved"

            state2 = workflow.start_enquiry_workflow(
                student_name="Test Student 2",
                student_email="test2@example.com",
                query="Can I get an internship supplementary exam waiver for 3 papers?",
                enquiry_id="ENQ-TEST-REJECT",
            )
            assert state2["workflow_status"] == "awaiting_human_approval"
            rejected = workflow.resume_enquiry_workflow(
                enquiry_id="ENQ-TEST-REJECT",
                decision="rejected",
                staff_name="Exam Officer",
                staff_notes="Missing faculty mentor endorsement letter.",
            )
            assert rejected["workflow_status"] == "rejected_logged"
            assert rejected["human_decision"] == "rejected"
        finally:
            workflow._CHECKPOINTER = orig_checkpointer
            workflow._GRAPH = orig_graph
            test_conn.close()
