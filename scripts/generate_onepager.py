"""Generate a crisp 1-page Use Case Articulation sheet (PDF + 200 DPI PNG)."""

from __future__ import annotations

from pathlib import Path
from fpdf import FPDF
from fpdf.enums import XPos, YPos
import pdfplumber

ROOT = Path(__file__).resolve().parent.parent
OUT_PDF = ROOT / "docs" / "Campus_Helpdesk_OnePage_UseCase.pdf"
OUT_PNG = ROOT / "docs" / "Campus_Helpdesk_OnePage_UseCase.png"


class OnePagerPDF(FPDF):
    def section(self, num_title: str, body: str | None = None):
        self.set_font("Helvetica", "B", 9.0)
        self.set_text_color(29, 78, 216)
        self.cell(0, 4.6, num_title, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_draw_color(191, 219, 254)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(1.0)
        if body:
            self.set_font("Helvetica", "", 7.9)
            self.set_text_color(30, 41, 59)
            self.multi_cell(0, 3.65, body)
            self.ln(1.2)

    def bullet(self, lead: str, text: str):
        self.set_font("Helvetica", "B", 7.8)
        self.set_text_color(15, 23, 42)
        x0 = self.get_x()
        self.cell(3.0, 3.55, "-")
        self.write(3.55, lead + " ")
        self.set_font("Helvetica", "", 7.8)
        self.set_text_color(30, 41, 59)
        self.write(3.55, text)
        self.ln(3.85)
        self.set_x(x0)


def build_one_pager() -> None:
    pdf = OnePagerPDF(orientation="P", unit="mm", format="A4")
    pdf.set_margins(10, 8, 10)
    pdf.set_auto_page_break(auto=False)
    pdf.add_page()

    # Header Banner
    pdf.set_fill_color(29, 78, 216)
    pdf.rect(10, 8, 190, 14.5, style="F")
    pdf.set_xy(13, 9.8)
    pdf.set_font("Helvetica", "B", 11.5)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 5.2, "Use Case Articulation: Campus Helpdesk Multi-Agent RAG Assistant", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_x(13)
    pdf.set_font("Helvetica", "", 8.2)
    pdf.set_text_color(219, 234, 254)
    pdf.cell(
        0,
        4.2,
        "Assignment 2 (Problem 1)  |  Northbridge Institute of Technology  |  Repo: github.com/Praphul-Raikar-19/AGENTIC_AI",
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.set_y(24.5)

    # 1. Use case
    pdf.section(
        "1. Use case",
        "Campus Helpdesk Assistant: An automated, human-supervised Multi-Agent RAG assistant that answers student enquiries "
        "on attendance, examinations, tuition fees, and central library rules using institutional PDFs, detects circular "
        "conflicts, and routes escalated decisions through staff approval and automated email delivery.",
    )

    # 2. Business Problem
    pdf.section(
        "2. Business Problem",
        "College regulations evolve across multi-page handbooks and departmental circulars issued by separate offices "
        "(Academic Council, Controller of Examinations, Dean of Academics, Chief Librarian, Finance Office). Manual helpdesk "
        "handling is slow, risks quoting superseded 2025 handbook clauses instead of 2026 amendments, misses unresolved "
        "inter-office conflicts (e.g., COE/2026/03 vs. DA/2026/03B), and lacks auditable staff sign-off for exceptional petitions.",
    )

    # 3. Objective
    pdf.section(
        "3. Objective",
        "Deliver a verifiable MAS + RAG application that: (i) grounds answers in retrieved passages with exact [Document, Page, "
        "Section] citations; (ii) consults a Policy Specialist over the A2A protocol in a separate OS process; (iii) resolves "
        "temporal amendments while escalating unresolved conflicts, missing evidence, or exceptional petitions to staff via "
        "LangGraph HITL; and (iv) triggers n8n intake, logging, and approved Gmail delivery verified via IMAP.",
    )

    # 4. Proposed Orchestration and Workflow
    pdf.section("4. Proposed Orchestration and Workflow")
    pdf.bullet(
        "Intake (n8n -> FastAPI):",
        "Student submits query via UI or n8n Webhook (POST /webhook/campus-enquiry), which logs JSONL intake and calls FastAPI POST /api/enquiries.",
    )
    pdf.bullet(
        "Enquiry Agent (CrewAI, LangGraph enquiry_node):",
        "Classifies topic (attendance, examinations, fees, library, out_of_scope), runs Hybrid RAG retrieval (top-6 chunks), and briefs the specialist.",
    )
    pdf.bullet(
        "Policy Specialist (CrewAI on Separate A2A Server :8001):",
        "Reached via A2A JSON-RPC SendMessage & Agent Card (/.well-known/agent-card.json); cross-checks circular dates/offices, flags conflicts/missing evidence, returns cited artifacts.",
    )
    pdf.bullet(
        "Response Reviewer & LangGraph Routing (reviewer_node):",
        "Audits citations and routes state conditionally to standard_verified, escalate_exceptional, or escalate_conflict_or_missing.",
    )
    pdf.bullet(
        "HITL Approval & n8n Email Dispatch:",
        "Pauses via SqliteSaver interrupt() in Streamlit (:8501); staff Approve/Reject resumes Command(resume=...) -> n8n decision webhook logs outcome & sends Gmail SMTP if approved (verified via IMAP SSL INBOX check).",
    )
    pdf.ln(1.0)

    # 5. Technology Used
    pdf.section(
        "5. Technology Used",
        "CrewAI 1.15.50 (Enquiry, Policy Specialist, Response Reviewer)  |  LangGraph 1.2.25 (StateGraph, CampusWorkflowState, "
        "SqliteSaver HITL)  |  a2a-sdk 1.4.0 (JSON-RPC v1.0 separate-process server)  |  Hybrid RAG (pdfplumber, SQLite/NumPy "
        "cosine, rank-bm25, Ollama nomic-embed-text)  |  Local LLM (Ollama llama3.2:latest, OpenAI/Gemini ready via .env)  |  "
        "FastAPI 0.165 + Streamlit 1.68  |  Docker n8n (SMTP + JSONL logging) & Python imaplib  |  pytest 9.2.",
    )

    # 6. Test cases and Expected outcome
    pdf.section("6. Test cases and Expected outcome (Live Verified E2E + Automated Pytest Suite)")
    headers = ["Test Case & ID", "Input Scenario", "Route & Expected Outcome", "Observed Result"]
    widths = [35, 58, 49, 48]
    rows = [
        [
            "TC1: Library Rules\nENQ-20261208-6F0ACC",
            "UG borrowing limit & daily overdue fine?",
            "standard_verified -> Reconcile LIB/2026/01 over Handbook; Approve & cite.",
            "PASS (A2A a5411e0f): Cited LIB/2026/01 p.1 S1-2 (6 books, INR 10/day); approved_dispatched.",
        ],
        [
            "TC2: Exam Conflict\nENQ-20261208-E6A27A",
            "Internship miss, 3 backlogs & late fee waiver?",
            "escalate_conflict_or_missing -> Flag COE vs DA conflict; Staff Approve.",
            "PASS (A2A 10cccb8b): Flagged unresolved COE/2026/03 vs DA/2026/03B; approved_dispatched.",
        ],
        [
            "TC3: Attendance\nENQ-20261208-2ACB78",
            "67% theory & 74% lab medical condonation?",
            "escalate_exceptional -> Apply AC/2026/02 limits; Staff Reject & log.",
            "PASS (A2A 80549237): Escalated exceptional petition; Staff rejected -> rejected_logged.",
        ],
        [
            "TC4: Missing Policy\nENQ-20261208-9FF136",
            "Are pets allowed in hostel rooms?",
            "escalate_conflict_or_missing -> Zero hallucination; pause for HITL.",
            "PASS (A2A 3419b219): 0 passages > 0.45 threshold (Citations: 0); awaiting_human_approval.",
        ],
        [
            "TC5: Automated Suite\ntests/test_workflow & ui",
            "Chunking, RAG, conflict, HITL, 4 UI tabs",
            "All unit, graph & Streamlit AppTest checks pass.",
            "PASS: pytest -v tests/ -> 7 passed in 12.01s; Agent API 0 console warnings.",
        ],
    ]
    pdf.set_font("Helvetica", "B", 7.4)
    pdf.set_fill_color(241, 245, 249)
    pdf.set_text_color(15, 23, 42)
    pdf.set_draw_color(203, 213, 225)
    for h, w in zip(headers, widths):
        pdf.cell(w, 4.8, h, border=1, fill=True)
    pdf.ln()
    pdf.set_font("Helvetica", "", 7.1)
    pdf.set_text_color(30, 41, 59)
    line_h = 3.25
    for row in rows:
        max_lines = max(
            len(pdf.multi_cell(w - 1.6, line_h, txt, dry_run=True, output="LINES"))
            for txt, w in zip(row, widths)
        )
        row_h = max_lines * line_h + 1.6
        x0, y0 = pdf.get_x(), pdf.get_y()
        for idx, (txt, w) in enumerate(zip(row, widths)):
            cx = x0 + sum(widths[:idx])
            pdf.rect(cx, y0, w, row_h)
            pdf.set_xy(cx + 0.8, y0 + 0.8)
            pdf.multi_cell(w - 1.6, line_h, txt)
        pdf.set_xy(x0, y0 + row_h)
    pdf.ln(1.6)

    # 7. Conclusion
    pdf.section(
        "7. Conclusion:",
        "The Campus Helpdesk Assistant fulfills multi-agent role separation, cross-process A2A exchange, citation-grounded "
        "Hybrid RAG, circular conflict detection, and LangGraph HITL approval/rejection across a working Streamlit and FastAPI "
        "stack. Live n8n Docker SMTP email sending and IMAP receipt verification are ready to execute once Docker Desktop and "
        "local .env Gmail App Password credentials are configured.",
    )

    # 8. Documents (ex: Git-repo)
    pdf.section(
        "8. Documents (ex: Git-repo)",
        "GitHub Repository: https://github.com/Praphul-Raikar-19/AGENTIC_AI (branch main)  |  Key Artifacts: README.md, "
        "docs/workflow_diagram.png, docs/Campus_Helpdesk_Report.pdf, n8n/campus_helpdesk_workflow.json, "
        "data/documents/*.pdf (6 policy PDFs), docs/evidence/*.json (4 E2E traces), tests/test_workflow.py, .env.example.",
    )

    pdf.set_y(-9.5)
    pdf.set_font("Helvetica", "I", 7.3)
    pdf.set_text_color(100, 116, 139)
    pdf.cell(0, 5, "Northbridge Campus Helpdesk MAS  |  1-Page Use Case Articulation  |  Page 1 of 1", align="C")

    OUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(OUT_PDF))
    print(f"Generated 1-page PDF: {OUT_PDF} ({pdf.page} page)")

    with pdfplumber.open(str(OUT_PDF)) as doc:
        assert len(doc.pages) == 1, f"Expected 1 page, got {len(doc.pages)}"
        doc.pages[0].to_image(resolution=200).save(str(OUT_PNG))
        print(f"Generated 1-page PNG: {OUT_PNG}")


if __name__ == "__main__":
    build_one_pager()
