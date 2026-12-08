"""CrewAI Enquiry Agent and Response Reviewer Agent for the Campus Helpdesk MAS."""

from __future__ import annotations

import json
import re
from typing import Any

from json_repair import repair_json

from src.agents.runtime_env import configure_runtime_env

configure_runtime_env()

from crewai import Agent, Crew, Process, Task  # noqa: E402

from src.agents.llm_factory import get_crewai_llm  # noqa: E402
from src.models import RetrievedPassage, SpecialistAnalysis  # noqa: E402
from src.rag.retriever import CampusRetriever  # noqa: E402


def _parse_json_output(raw_text: str) -> dict[str, Any]:
    text = raw_text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    if fence:
        text = fence.group(1)
    else:
        brace = re.search(r"(\{.*\})", text, re.DOTALL)
        if brace:
            text = brace.group(1)
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    try:
        repaired = repair_json(text, return_objects=True)
        if isinstance(repaired, dict):
            return repaired
    except Exception:
        pass
    return {}


def _classify_category_heuristic(query: str) -> str:
    q = query.lower()
    if any(w in q for w in ("attendance", "medical", "condonation", "detained", "lab", "hospital")):
        return "attendance"
    if any(w in q for w in ("exam", "supplementary", "backlog", "cia", "ese", "internship", "late registration")):
        return "examinations"
    if any(w in q for w in ("fee", "tuition", "refund", "installment", "scholarship", "deferment", "hold")):
        return "fees"
    if any(w in q for w in ("library", "book", "borrow", "overdue", "fine", "vpn", "ieee", "journal")):
        return "library"
    return "general"


def run_enquiry_agent(query: str, student_name: str) -> dict[str, Any]:
    """Agent 1 (CrewAI): Triage student enquiry, retrieve RAG evidence, brief specialist."""
    retriever = CampusRetriever()
    passages: list[RetrievedPassage] = retriever.retrieve(query, top_k=6, min_score=0.45)

    passage_preview = (
        "\n".join(
            f"- [{p.source}, Page {p.page}, {p.section}] (score={p.score}): {p.content[:220]}"
            for p in passages
        )
        if passages
        else "No candidate policy passages met relevance threshold."
    )

    llm = get_crewai_llm(temperature=0.1)
    enquiry_agent = Agent(
        role="Campus Helpdesk Enquiry Coordinator",
        goal=(
            "Classify the student's campus helpdesk query across attendance, examinations, "
            "fees, library, or out-of-scope; identify any special requests or potential "
            "exceptions; and prepare a concise brief for the A2A Policy Specialist."
        ),
        backstory=(
            "You are the front-desk coordinator for Northbridge Institute of Technology. "
            "You triage incoming student enquiries from n8n and UI channels, run initial "
            "policy search, and prepare clear briefs for the Policy Specialist."
        ),
        llm=llm,
        verbose=False,
        allow_delegation=False,
        max_iter=2,
    )

    task = Task(
        description=f"""Triage this incoming campus helpdesk enquiry.

Student: {student_name}
Enquiry: {query}

Initial RAG Search Candidates:
{passage_preview}

Return ONLY valid JSON with:
{{
  "category": "attendance | examinations | fees | library | out_of_scope",
  "intent_summary": "1-2 sentence summary of what the student is asking",
  "exception_requested": true or false,
  "specialist_brief": "Focused question/instructions for the A2A Policy Specialist"
}}""",
        expected_output="JSON object with category, intent_summary, exception_requested, and specialist_brief",
        agent=enquiry_agent,
    )

    crew = Crew(
        agents=[enquiry_agent],
        tasks=[task],
        process=Process.sequential,
        verbose=False,
    )
    raw = str(crew.kickoff())
    parsed = _parse_json_output(raw)

    category = str(parsed.get("category") or "").strip().lower()
    valid_cats = {"attendance", "examinations", "fees", "library", "out_of_scope"}
    if category not in valid_cats:
        category = _classify_category_heuristic(query) if passages else "out_of_scope"
    if not passages:
        category = "out_of_scope"

    return {
        "category": category,
        "intent_summary": str(parsed.get("intent_summary") or f"Student enquiry regarding {category}."),
        "exception_requested": bool(parsed.get("exception_requested", False)),
        "specialist_brief": str(parsed.get("specialist_brief") or query),
        "passages": passages,
        "raw_agent_output": raw,
    }


def _format_citations_block(specialist: SpecialistAnalysis) -> str:
    if not specialist.citations:
        return "Sources Cited: None (no supporting campus policy document found)."
    lines = ["Sources Cited:"]
    for c in specialist.citations:
        lines.append(f"- [{c.source}, Page {c.page}, {c.section}]")
    return "\n".join(lines)


def run_response_reviewer_agent(
    query: str,
    student_name: str,
    enquiry_analysis: dict[str, Any],
    specialist: SpecialistAnalysis,
) -> dict[str, Any]:
    """Agent 3 (CrewAI): Audit grounding, citations, conflicts, and determine HITL escalation."""
    has_unresolved_conflict = any(not c.is_resolved for c in specialist.conflicts_detected)
    has_resolved_amendment = any(c.is_resolved for c in specialist.conflicts_detected)

    # Mandatory deterministic escalation guardrails
    escalation_reasons: list[str] = []
    if specialist.missing_evidence:
        escalation_reasons.append(
            f"Missing Evidence: {specialist.missing_evidence_reason or 'No policy found in supplied documents.'}"
        )
    if has_unresolved_conflict:
        for c in specialist.conflicts_detected:
            if not c.is_resolved:
                escalation_reasons.append(
                    f"Unresolved Circular Conflict ({c.doc_a} vs {c.doc_b}): {c.summary}"
                )
    if specialist.is_exceptional_case:
        escalation_reasons.append(
            f"Exceptional Case Petition: {specialist.exceptional_case_reason or 'Requires staff approval.'}"
        )
    if not specialist.missing_evidence and len(specialist.citations) == 0:
        escalation_reasons.append("Grounding Check Failed: No verified RAG citations attached.")

    needs_escalation = len(escalation_reasons) > 0

    citations_block = _format_citations_block(specialist)
    conflicts_text = (
        "\n".join(
            f"- [{('RESOLVED' if c.is_resolved else 'UNRESOLVED')}] {c.doc_a} vs {c.doc_b}: {c.summary}"
            for c in specialist.conflicts_detected
        )
        if specialist.conflicts_detected
        else "None"
    )

    llm = get_crewai_llm(temperature=0.1)
    reviewer_agent = Agent(
        role="Campus Response Reviewer & Compliance Auditor",
        goal=(
            "Verify that every statement in the draft reply is grounded in the Policy Specialist's "
            "cited documents, clearly explain any superseded circulars or unresolved conflicts, "
            "and prepare a clear, polite student-ready draft for staff review or dispatch."
        ),
        backstory=(
            "You are the quality and compliance reviewer for Northbridge Campus Helpdesk. "
            "You enforce strict citation integrity (Source, Page, Section) and ensure unresolved "
            "conflicts, missing rules, and exceptional requests are escalated cleanly to human staff."
        ),
        llm=llm,
        verbose=False,
        allow_delegation=False,
        max_iter=2,
    )

    task = Task(
        description=f"""Review and polish the draft student response below.

Student Name: {student_name}
Student Query: {query}
Enquiry Triage: {enquiry_analysis.get('intent_summary', '')}
Policy Specialist Status: {specialist.policy_status}
Policy Specialist Summary: {specialist.specialist_summary}
Recommended Specialist Answer:
{specialist.recommended_answer}

Detected Circular Conflicts / Amendments:
{conflicts_text}

Verified Citations:
{citations_block}

Mandatory Escalation Flags:
{escalation_reasons if escalation_reasons else "None"}

Instructions:
1. Address the student politely by name ({student_name}).
2. Preserve all exact factual rules, amounts, dates, and inline [Filename.pdf, Page X, Section Y] citations.
3. If there is a resolved amendment, briefly note which circular supersedes the 2025 Handbook.
4. If there is an unresolved conflict, missing evidence, or an exceptional petition, state clearly that the case has been flagged for Campus Staff adjudication/approval before final confirmation.
5. Sign off strictly as "Northbridge Campus Helpdesk Team" — never output bracket placeholders like [Your Name].
6. Append the exact "Sources Cited:" block at the bottom (unless citations are none).

Return ONLY valid JSON:
{{
  "review_passed": true or false,
  "review_notes": "Brief compliance audit summary for staff",
  "draft_response": "Complete polished student email/response text including inline citations and Sources Cited block"
}}""",
        expected_output="JSON object with review_passed, review_notes, and draft_response",
        agent=reviewer_agent,
    )

    crew = Crew(
        agents=[reviewer_agent],
        tasks=[task],
        process=Process.sequential,
        verbose=False,
    )
    raw = str(crew.kickoff())
    parsed = _parse_json_output(raw)

    draft_response = str(parsed.get("draft_response") or "").strip()
    draft_response = draft_response.replace("[Your Name]", "Northbridge Campus Helpdesk Team")
    if not draft_response:
        draft_response = (
            f"Dear {student_name},\n\n"
            f"{specialist.recommended_answer}\n\n"
            f"{citations_block}"
        )

    # Ensure verified citations always appear in the reviewed draft
    if specialist.citations and "Sources Cited:" not in draft_response:
        draft_response = f"{draft_response.rstrip()}\n\n{citations_block}"

    review_notes = str(parsed.get("review_notes") or "").strip()
    if not review_notes:
        if needs_escalation:
            review_notes = "Escalated for mandatory staff review due to: " + "; ".join(escalation_reasons)
        elif has_resolved_amendment:
            review_notes = "Verified grounding and temporal circular precedence."
        else:
            review_notes = "Verified grounding against campus policy documents."

    if specialist.missing_evidence or has_unresolved_conflict:
        route_category = "escalate_conflict_or_missing"
    elif specialist.is_exceptional_case:
        route_category = "escalate_exceptional"
    else:
        route_category = "standard_verified"

    return {
        "review_passed": not needs_escalation,
        "review_notes": review_notes,
        "draft_response": draft_response,
        "needs_escalation": needs_escalation,
        "escalation_reasons": escalation_reasons,
        "route_category": route_category,
        "raw_agent_output": raw,
    }
