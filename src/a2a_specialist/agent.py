"""CrewAI Policy Specialist Agent executing inside the standalone A2A server process."""

from __future__ import annotations

import json
import re
from typing import Any

from json_repair import repair_json

from src.agents.runtime_env import configure_runtime_env

configure_runtime_env()

from crewai import Agent, Crew, Process, Task  # noqa: E402

from src.agents.llm_factory import get_crewai_llm  # noqa: E402
from src.models import (  # noqa: E402
    Citation,
    ConflictItem,
    RetrievedPassage,
    SpecialistAnalysis,
)
from src.rag.retriever import CampusRetriever  # noqa: E402


def _extract_json_block(raw_text: str) -> dict[str, Any]:
    text = raw_text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    if fence:
        text = fence.group(1)
    else:
        brace = re.search(r"(\{.*\})", text, re.DOTALL)
        if brace:
            text = brace.group(1)
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass
    try:
        repaired = repair_json(text, return_objects=True)
        if isinstance(repaired, dict):
            return repaired
    except Exception:
        pass
    return {}


def _detect_policy_conflicts_and_flags(
    query: str, passages: list[RetrievedPassage]
) -> dict[str, Any]:
    """Cross-check retrieved circulars for supersessions, inter-office conflicts, and exceptions."""
    q_lower = query.lower()
    sources = {p.source for p in passages}
    conflicts: list[ConflictItem] = []

    # 1. Check unresolved inter-office conflict: COE/2026/03 vs DA/2026/03B
    has_coe = "Circular_Exam_Controller_2026_03.pdf" in sources
    has_da = "Circular_Dean_Academics_2026_03B.pdf" in sources
    internship_terms = any(
        w in q_lower
        for w in ("internship", "competition", "makeup", "supplementary", "backlog", "waiver", "late fee")
    )
    if (has_coe and has_da) or (has_da and internship_terms) or (
        has_coe and any(w in q_lower for w in ("internship", "competition", "dean"))
    ):
        conflicts.append(
            ConflictItem(
                conflict_type="unresolved_inter_office_conflict",
                topic="Examinations: Supplementary Cap & Late Registration Fee Waiver",
                doc_a="Circular_Exam_Controller_2026_03.pdf (COE/2026/03, 2026-03-05)",
                doc_b="Circular_Dean_Academics_2026_03B.pdf (DA/2026/03B, 2026-03-08)",
                summary=(
                    "COE/2026/03 caps supplementary registrations at 2 papers and prohibits late-fee "
                    "waivers (INR 1,500), whereas DA/2026/03B permits up to 4 papers and 100% late-fee "
                    "waiver for accredited internship/competition duty without rescinding COE/2026/03."
                ),
                is_resolved=False,
                resolution_note=(
                    "Requires Examination & Academic Staff adjudication per DA/2026/03B Section 2."
                ),
            )
        )

    # 2. Check resolved temporal amendments (Handbook vs 2026 circulars)
    if (
        "Academic_Regulations_Handbook_2025.pdf" in sources
        and "Circular_Library_Update_2026_01.pdf" in sources
    ):
        conflicts.append(
            ConflictItem(
                conflict_type="superseded_amendment",
                topic="Library Borrowing Entitlement & Overdue Fine",
                doc_a="Academic_Regulations_Handbook_2025.pdf (Sections 4.1 & 4.2, 2025-08-01)",
                doc_b="Circular_Library_Update_2026_01.pdf (LIB/2026/01, 2026-01-18)",
                summary=(
                    "Handbook limits UG to 4 books and INR 5/day fine; Circular LIB/2026/01 "
                    "explicitly supersedes those limits to 6 books (UG) / 8 books (PG) and "
                    "INR 10/day after a 2-day grace period."
                ),
                is_resolved=True,
                resolution_note="Resolved by temporal precedence: Circular LIB/2026/01 (2026-01-18) supersedes Handbook 2025.",
            )
        )

    if (
        "Academic_Regulations_Handbook_2025.pdf" in sources
        and "Circular_Attendance_Amendment_2026_02.pdf" in sources
    ):
        conflicts.append(
            ConflictItem(
                conflict_type="superseded_amendment",
                topic="Attendance Medical Condonation & Lab Attendance",
                doc_a="Academic_Regulations_Handbook_2025.pdf (Sections 1.2 & 1.3, 2025-08-01)",
                doc_b="Circular_Attendance_Amendment_2026_02.pdf (AC/2026/02, 2026-02-10)",
                summary=(
                    "Handbook 2025 allowed 65% theory condonation (14-day certificate window) and 5% "
                    "HOD lab condonation; Circular AC/2026/02 raises theory floor to 70% (7-day window) "
                    "and bars routine lab condonation below 75%."
                ),
                is_resolved=True,
                resolution_note="Resolved by temporal precedence: Circular AC/2026/02 (2026-02-10) supersedes Handbook 2025.",
            )
        )

    if (
        "Academic_Regulations_Handbook_2025.pdf" in sources
        and "Circular_Exam_Controller_2026_03.pdf" in sources
        and not any(c.conflict_type == "unresolved_inter_office_conflict" for c in conflicts)
    ):
        conflicts.append(
            ConflictItem(
                conflict_type="superseded_amendment",
                topic="Regular Late Exam Fee & General Supplementary Cap",
                doc_a="Academic_Regulations_Handbook_2025.pdf (Sections 2.2 & 2.3, 2025-08-01)",
                doc_b="Circular_Exam_Controller_2026_03.pdf (COE/2026/03, 2026-03-05)",
                summary=(
                    "COE/2026/03 amends Handbook late fee from INR 500 to INR 1,500 and reduces "
                    "general supplementary cap from 3 to 2 papers."
                ),
                is_resolved=True,
                resolution_note="Resolved by temporal precedence: Circular COE/2026/03 supersedes Handbook 2025.",
            )
        )

    # 3. Exceptional case checks (condonation, fee refund > 10k, medical waiver, appeal)
    exceptional_keywords = (
        "condonation",
        "hospitalization",
        "hospitalized",
        "medical",
        "waiver",
        "exception",
        "extraordinary",
        "detained",
        "refund",
        "deferment",
        "installment",
        "hardship",
    )
    is_exceptional = any(k in q_lower for k in exceptional_keywords)
    # Check specific attendance percentages below 70% theory / 75% lab
    pcts = [int(x) for x in re.findall(r"(\d{1,3})\s*%", query)]
    below_threshold = any(p < 75 for p in pcts)
    if below_threshold and any(w in q_lower for w in ("attendance", "theory", "lab", "practical", "condonation")):
        is_exceptional = True

    exceptional_reason = ""
    if is_exceptional:
        if below_threshold:
            exceptional_reason = (
                "Student attendance falls below the standard condonation/lab threshold under Circular "
                "AC/2026/02 (70% theory floor / 75% lab mandatory) and requires formal Staff & Dean review."
            )
        else:
            exceptional_reason = (
                "Enquiry involves an exceptional petition (medical condonation, fee waiver/refund/deferment, "
                "or special exemption) requiring staff verification and approval."
            )

    # 4. Missing evidence check
    missing_evidence = len(passages) == 0 or max((p.score for p in passages), default=0.0) < 0.45
    missing_reason = ""
    if missing_evidence:
        missing_reason = (
            "No supplied campus regulation or circular provides authoritative rules covering this topic "
            "(all retrieved passages fell below relevance threshold)."
        )

    return {
        "conflicts": conflicts,
        "is_exceptional": is_exceptional,
        "exceptional_reason": exceptional_reason,
        "missing_evidence": missing_evidence,
        "missing_reason": missing_reason,
    }


def _merge_passages(
    initial: list[RetrievedPassage], fresh: list[RetrievedPassage], limit: int = 8
) -> list[RetrievedPassage]:
    by_id: dict[str, RetrievedPassage] = {}
    for p in list(initial) + list(fresh):
        if p.chunk_id not in by_id or p.score > by_id[p.chunk_id].score:
            by_id[p.chunk_id] = p
    return sorted(by_id.values(), key=lambda x: x.score, reverse=True)[:limit]


def analyze_policy_with_specialist(
    query: str,
    category: str = "general",
    candidate_passages: list[dict[str, Any]] | None = None,
) -> SpecialistAnalysis:
    """Run the CrewAI Policy Specialist Agent + structured conflict & grounding validation."""
    retriever = CampusRetriever()
    fresh_passages = retriever.retrieve(query, top_k=6, min_score=0.45)

    initial_passages = [
        RetrievedPassage(**p) for p in (candidate_passages or []) if isinstance(p, dict)
    ]
    merged_passages = _merge_passages(initial_passages, fresh_passages, limit=8)

    # If domain includes examinations/supplementary/internship, ensure both circulars are inspected
    if category == "examinations" or any(
        w in query.lower()
        for w in ("supplementary", "backlog", "internship", "late fee", "late registration")
    ):
        extra = retriever.retrieve(
            "Controller of Examinations COE/2026/03 Dean Academics DA/2026/03B supplementary",
            top_k=4,
            min_score=0.40,
        )
        merged_passages = _merge_passages(merged_passages, extra, limit=8)

    guardrails = _detect_policy_conflicts_and_flags(query, merged_passages)
    conflicts: list[ConflictItem] = guardrails["conflicts"]
    has_unresolved_conflict = any(not c.is_resolved for c in conflicts)

    if guardrails["missing_evidence"]:
        return SpecialistAnalysis(
            policy_status="missing_evidence",
            specialist_summary=(
                "Policy Specialist search across all 6 indexed campus policy PDFs found no "
                "authoritative evidence addressing this question."
            ),
            recommended_answer=(
                "I could not find any official college handbook section or circular addressing your "
                "question in our policy repository. Because policy evidence is missing, I am escalating "
                "your enquiry to campus administrative staff for an official response."
            ),
            conflicts_detected=[],
            missing_evidence=True,
            missing_evidence_reason=guardrails["missing_reason"],
            is_exceptional_case=False,
            exceptional_case_reason="",
            citations=[],
        )

    evidence_text = "\n\n".join(
        f"Passage {i+1} -> Filename: {p.source} | DocCode: {p.doc_code} | IssuedBy: {p.issued_by} | "
        f"Effective: {p.effective_date} | Page: {p.page} | Section: {p.section} | Score: {p.score}\n"
        f"Excerpt: {p.content}"
        for i, p in enumerate(merged_passages)
    )
    conflict_brief = (
        "\n".join(
            f"- {c.conflict_type} ({'RESOLVED' if c.is_resolved else 'UNRESOLVED'}): "
            f"{c.doc_a} vs {c.doc_b} -> {c.summary}"
            for c in conflicts
        )
        if conflicts
        else "None detected."
    )

    llm = get_crewai_llm(temperature=0.1)
    specialist_agent = Agent(
        role="Senior Campus Policy Specialist",
        goal=(
            "Interpret college regulations accurately from retrieved evidence, reconcile "
            "superseding circulars by effective date, flag unresolved inter-office conflicts, "
            "and ground every statement in exact document, page, and section citations."
        ),
        backstory=(
            "You are the authoritative institutional policy specialist at Northbridge Institute of "
            "Technology reachable over the A2A protocol. You never fabricate rules not present in "
            "retrieved policy documents and always protect students from outdated or conflicting circulars."
        ),
        llm=llm,
        verbose=False,
        allow_delegation=False,
        max_iter=2,
    )

    task_prompt = f"""Analyze this student campus enquiry strictly using the retrieved policy passages below.

Student Enquiry: {query}
Classified Category: {category}

Retrieved Policy Passages:
{evidence_text}

Pre-detected Circular Relationships:
{conflict_brief}

Instructions:
1. Base every factual claim ONLY on the Retrieved Policy Passages above.
2. Note effective dates: newer 2026 circulars supersede older 2025 Handbook sections when explicitly stated.
3. If there is an UNRESOLVED inter-office conflict (e.g. COE/2026/03 vs DA/2026/03B) or an exceptional petition (below-threshold medical condonation, fee waiver/refund > INR 10,000), explicitly highlight that staff adjudication is required.
4. Cite sources inline using exact PDF filenames like [Circular_Library_Update_2026_01.pdf, Page 1, Section 2] — NEVER write passage index numbers like [1] or [Passage 1].

Return ONLY valid JSON with keys:
{{
  "specialist_summary": "2-3 sentence technical policy assessment for the Response Reviewer",
  "recommended_answer": "Clear student-facing grounded answer with inline [Filename.pdf, Page X, Section Y] citations",
  "cited_indices": [1, 2]
}}"""

    task = Task(
        description=task_prompt,
        expected_output="Valid JSON object with specialist_summary, recommended_answer, and cited_indices",
        agent=specialist_agent,
    )
    crew = Crew(
        agents=[specialist_agent],
        tasks=[task],
        process=Process.sequential,
        verbose=False,
    )
    raw_output = str(crew.kickoff())
    parsed = _extract_json_block(raw_output)

    specialist_summary = str(parsed.get("specialist_summary") or "").strip()
    recommended_answer = str(parsed.get("recommended_answer") or "").strip()
    cited_indices = parsed.get("cited_indices")

    # Fallback cleanly if local LLM returned plain prose instead of JSON
    if not recommended_answer:
        recommended_answer = raw_output.strip()
    if not specialist_summary:
        specialist_summary = (
            f"Evaluated {len(merged_passages)} policy passages across "
            f"{len({p.source for p in merged_passages})} document(s)."
        )

    # Validate citations strictly against retrieved passages (never allow hallucinated citations)
    citations: list[Citation] = []
    chosen: list[RetrievedPassage] = []
    if isinstance(cited_indices, list):
        for idx in cited_indices:
            if isinstance(idx, int) and 1 <= idx <= len(merged_passages):
                chosen.append(merged_passages[idx - 1])
    if not chosen:
        chosen = [p for p in merged_passages[:4] if p.score >= 0.45]

    seen_cit = set()
    for p in chosen:
        key = (p.source, p.page, p.section)
        if key in seen_cit:
            continue
        seen_cit.add(key)
        citations.append(
            Citation(
                source=p.source,
                page=p.page,
                section=p.section,
                quote=p.content[:260],
            )
        )

    if has_unresolved_conflict:
        status = "unresolved_conflict"
    elif guardrails["is_exceptional"]:
        status = "exceptional_case"
    elif conflicts:
        status = "resolved_with_amendment"
    else:
        status = "clear_policy"

    return SpecialistAnalysis(
        policy_status=status,
        specialist_summary=specialist_summary,
        recommended_answer=recommended_answer,
        conflicts_detected=conflicts,
        missing_evidence=False,
        missing_evidence_reason="",
        is_exceptional_case=guardrails["is_exceptional"],
        exceptional_case_reason=guardrails["exceptional_reason"],
        citations=citations,
    )
