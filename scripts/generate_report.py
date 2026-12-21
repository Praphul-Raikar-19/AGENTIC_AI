"""Generate a clean 2-page PDF report for Assignment 2: Campus Helpdesk Multi-Agent RAG."""

from __future__ import annotations

from pathlib import Path
from fpdf import FPDF
from fpdf.enums import XPos, YPos
import pdfplumber

ROOT = Path(__file__).resolve().parent.parent
OUT_PDF = ROOT / "docs" / "Campus_Helpdesk_Report.pdf"
DIAGRAM_PNG = ROOT / "docs" / "workflow_diagram.png"


class ReportPDF(FPDF):
    def header(self):
        if self.page_no() == 1:
            return
        self.set_font("Helvetica", "B", 8.5)
        self.set_text_color(71, 85, 105)
        self.cell(
            0,
            5,
            "Campus Helpdesk Multi-Agent RAG Assistant  |  Assignment 2 Report",
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
            align="R",
        )
        self.set_draw_color(203, 213, 225)
        self.line(12, self.get_y() + 1, 198, self.get_y() + 1)
        self.ln(3)

    def footer(self):
        self.set_y(-11)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(100, 116, 139)
        self.cell(
            0,
            6,
            f"Northbridge Campus Helpdesk MAS (github.com/Praphul-Raikar-19/AGENTIC_AI)  |  Page {self.page_no()} of 2",
            align="C",
        )

    def section_heading(self, title: str):
        self.set_font("Helvetica", "B", 10.5)
        self.set_text_color(29, 78, 216)
        self.cell(0, 6, title, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_draw_color(191, 219, 254)
        self.line(12, self.get_y(), 198, self.get_y())
        self.ln(2)
        self.set_text_color(15, 23, 42)

    def body_text(self, text: str, size: float = 8.8, line_h: float = 4.3):
        self.set_font("Helvetica", "", size)
        self.set_text_color(30, 41, 59)
        self.multi_cell(0, line_h, text)
        self.ln(1.5)

    def bullet(self, lead: str, text: str, size: float = 8.5, line_h: float = 4.1):
        self.set_font("Helvetica", "B", size)
        self.set_text_color(15, 23, 42)
        x0 = self.get_x()
        self.cell(3.5, line_h, "-")
        self.write(line_h, lead + " ")
        self.set_font("Helvetica", "", size)
        self.set_text_color(30, 41, 59)
        self.write(line_h, text)
        self.ln(line_h + 0.8)
        self.set_x(x0)

    def draw_table(
        self,
        headers: list[str],
        rows: list[list[str]],
        widths: list[float],
        font_size: float = 7.7,
        line_h: float = 3.8,
    ):
        # Header row
        self.set_font("Helvetica", "B", font_size)
        self.set_fill_color(241, 245, 249)
        self.set_text_color(15, 23, 42)
        self.set_draw_color(203, 213, 225)
        for h, w in zip(headers, widths):
            self.cell(w, 5.5, h, border=1, fill=True)
        self.ln()

        # Body rows with wrapped height alignment
        self.set_font("Helvetica", "", font_size)
        self.set_text_color(30, 41, 59)
        for row in rows:
            max_lines = 1
            for cell_txt, w in zip(row, widths):
                lines = self.multi_cell(w - 2, line_h, cell_txt, dry_run=True, output="LINES")
                max_lines = max(max_lines, len(lines))
            row_h = max_lines * line_h + 2.2
            x_start = self.get_x()
            y_start = self.get_y()
            for idx, (cell_txt, w) in enumerate(zip(row, widths)):
                cx = x_start + sum(widths[:idx])
                self.rect(cx, y_start, w, row_h)
                self.set_xy(cx + 1, y_start + 1.1)
                self.multi_cell(w - 2, line_h, cell_txt)
            self.set_xy(x_start, y_start + row_h)
        self.ln(2.2)


def build_report() -> None:
    pdf = ReportPDF(orientation="P", unit="mm", format="A4")
    pdf.set_margins(12, 11, 12)
    pdf.set_auto_page_break(auto=False)

    # =========================================================================
    # PAGE 1: Problem, Stack, Agent Roles & Architecture Diagram
    # =========================================================================
    pdf.add_page()

    # Title banner
    pdf.set_fill_color(29, 78, 216)
    pdf.rect(12, 11, 186, 20, style="F")
    pdf.set_xy(15, 13.5)
    pdf.set_font("Helvetica", "B", 13)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 6.5, "Assignment 2: Multi-Agent Systems with RAG", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_x(15)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(219, 234, 254)
    pdf.cell(
        0,
        5,
        "Problem 1: Campus Helpdesk Assistant  |  Repo: github.com/Praphul-Raikar-19/AGENTIC_AI (e0a3c55)",
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.set_y(34)

    pdf.section_heading("1. Problem Statement & Technical Architecture")
    pdf.body_text(
        "The Campus Helpdesk Assistant answers student queries covering attendance, examinations, tuition fees, "
        "and central library rules using institutional policy PDFs (Northbridge Institute of Technology). Because "
        "college handbooks are frequently amended by later departmental circulars, the system grounds every claim "
        "in page- and section-cited passages, consults an independent Policy Specialist over the A2A protocol in "
        "a separate OS process, detects superseded amendments vs. unresolved inter-office circular conflicts, "
        "pauses at a persistent Human-in-the-Loop (HITL) staff gate, and integrates n8n for intake, logging, "
        "and human-approved email dispatch verified via IMAP."
    )
    pdf.body_text(
        "Stack: CrewAI 1.15.50 (3 distinct collaborating agents) | LangGraph 1.2.25 (conditional routing, shared "
        "CampusWorkflowState, SqliteSaver interrupt/resume) | a2a-sdk 1.4.0 (JSON-RPC v1.0 server on port 8001) | "
        "Hybrid RAG (pdfplumber + Ollama nomic-embed-text SQLite/NumPy cosine + BM25 RRF) | Local LLM (Ollama "
        "llama3.2:latest, configurable to OpenAI/Gemini via .env) | FastAPI (:8000) + Streamlit (:8501) + Docker n8n (:5678).",
        size=8.2,
        line_h=3.9,
    )

    pdf.section_heading("2. Distinct Agent Roles & Cross-Process Collaboration")
    pdf.draw_table(
        headers=["Agent Role", "Runtime & Protocol", "Core Responsibilities"],
        widths=[42, 46, 98],
        rows=[
            [
                "1. Enquiry Agent\n(CrewAI Coordinator)",
                "LangGraph enquiry_node\nFastAPI process (:8000)",
                "Classifies query domain (attendance, examinations, fees, library, out_of_scope), runs initial Hybrid RAG retrieval, detects exception cues, and builds a specialist brief.",
            ],
            [
                "2. Policy Specialist\n(CrewAI Specialist)",
                "Standalone A2A Server\nSeparate OS process (:8001)\nJSON-RPC SendMessage",
                "Exposed via Agent Card (/.well-known/agent-card.json). Runs deep RAG cross-checks, evaluates circular dates & issuing offices, flags unresolved conflicts/missing evidence, and returns cited artifacts.",
            ],
            [
                "3. Response Reviewer\n(CrewAI Compliance)",
                "LangGraph reviewer_node\nFastAPI process (:8000)",
                "Audits specialist response against retrieved chunks, enforces [Filename.pdf, Page X, Section Y] citations, triggers mandatory HITL flags, and routes to escalation or sign-off.",
            ],
        ],
    )

    pdf.section_heading("3. End-to-End Multi-Agent Workflow Diagram")
    if DIAGRAM_PNG.exists():
        # Center image cleanly inside remaining Page 1 space
        pdf.image(str(DIAGRAM_PNG), x=14, y=pdf.get_y() + 1, w=182)

    # =========================================================================
    # PAGE 2: Corpus, RAG Grounding, Live Evidence, HITL & n8n Verification
    # =========================================================================
    pdf.add_page()

    pdf.section_heading("4. Sample Campus Policy Corpus & Hybrid RAG Grounding")
    pdf.body_text(
        "Six synthetic college PDFs (23 section-level chunks) were authored via data/generate_sample_pdfs.py with "
        "explicit page numbers, section titles, issuing authorities, and effective dates to exercise normal rules, "
        "temporal supersession, unresolved inter-office conflicts, exceptional petitions, and out-of-scope gaps:"
    )
    pdf.draw_table(
        headers=["Document (data/documents/)", "Code & Date", "Authority", "Policy Role in Testing"],
        widths=[67, 29, 32, 58],
        rows=[
            [
                "Academic_Regulations_Handbook_2025.pdf",
                "HANDBOOK-2025\n2025-08-01",
                "Academic Council",
                "4-page base handbook: Attendance (p.1), Exams (p.2), Fees (p.3), Library (p.4).",
            ],
            [
                "Circular_Library_Update_2026_01.pdf",
                "LIB/2026/01\n2026-01-18",
                "Chief Librarian",
                "Supersedes Handbook §4.1-4.2 (6 UG books, 2-day grace, INR 10/day fine).",
            ],
            [
                "Circular_Fee_Installment_Scholarship_2026_01.pdf",
                "FIN/2026/01\n2026-01-25",
                "Finance Office",
                "2-installment tuition option, 45-day deferment, staff approval > INR 10k refund.",
            ],
            [
                "Circular_Attendance_Amendment_2026_02.pdf",
                "AC/2026/02\n2026-02-10",
                "Academic Council",
                "Supersedes §1.2-1.3 (70% theory floor, 7-day window, no routine lab condonation).",
            ],
            [
                "Circular_Exam_Controller_2026_03.pdf",
                "COE/2026/03\n2026-03-05",
                "Controller of Exams",
                "Amends §2.2-2.3 (INR 1,500 late fee, no counter waiver, max 2 backlogs).",
            ],
            [
                "Circular_Dean_Academics_2026_03B.pdf",
                "DA/2026/03B\n2026-03-08",
                "Dean of Academics",
                "Conflicts with COE/2026/03 (grants 4 backlogs & 100% fee waiver for internships).",
            ],
        ],
        font_size=7.4,
        line_h=3.5,
    )

    pdf.section_heading("5. Observed Verification Results (Live Docker + n8n E2E Run & Automated Tests)")
    pdf.body_text(
        "All 4 scenarios executed end-to-end across Docker Compose services (a2a-specialist:8001, backend:8000, "
        "streamlit-ui:8501, n8n:5678) with host Ollama (llama3.2:latest + nomic-embed-text). Saved artifacts are "
        "in docs/evidence/*.json and n8n_*.jsonl. Automated suite passed: pytest -v tests/ -> 7 passed in 44.29s.",
        size=8.4,
        line_h=4.0,
    )
    pdf.draw_table(
        headers=["Scenario & Enquiry ID", "A2A Task ID & Latency", "Route & HITL Outcome", "Verified Grounding, n8n & IMAP Receipt"],
        widths=[41, 46, 40, 59],
        rows=[
            [
                "1. Library Rules\nENQ-20261221-7EAF54",
                "0930fb8a-ed61-486b-\n8fda-1111fd1d6bc2\n8,562.6 ms",
                "standard_verified\nApproved\n(approved_dispatched)",
                "Resolved HANDBOOK vs LIB/2026/01; cited LIB p.1 S1-2; n8n SMTP sent & IMAP INBOX verified.",
            ],
            [
                "2. Internship Exam\nENQ-20261221-E8ABE4",
                "ab79eb79-a5fd-47f3-\n9077-e4372615ef93\n7,311.8 ms",
                "escalate_conflict_or_missing\nApproved\n(approved_dispatched)",
                "Flagged COE/2026/03 vs DA/2026/03B (6 cites); Dean approved, SMTP sent & IMAP verified (UID 2).",
            ],
            [
                "3. Medical Attendance\nENQ-20261221-F06C94",
                "d0d2ddaa-7b6e-4903-\n8943-1edd19a1ff02\n10,064.8 ms",
                "escalate_exceptional\nRejected\n(rejected_logged)",
                "Escalated under AC/2026/02 (2 citations); rejected pending CMO proof -> n8n email_sent=false.",
            ],
            [
                "4. Hostel Pets\nENQ-20261221-74CC0E",
                "dc632742-96c3-46f9-\n87a9-618298da7ad3\n124.5 ms",
                "escalate_conflict_or_missing\nPaused\n(awaiting_human_approval)",
                "Zero passages met threshold (Citations: 0); n8n intake logged & paused without hallucination.",
            ],
        ],
        font_size=7.4,
        line_h=3.6,
    )

    pdf.section_heading("6. Docker n8n Execution, IMAP Receipt Verification & Deployment Status")
    pdf.bullet(
        "n8n Live Execution (n8n/campus_helpdesk_workflow.json):",
        "Published workflow FNlQHc7aYPRLZsHP ran live in campus_helpdesk_n8n (:5678): logged 4 webhook intakes "
        "(n8n_intake_log.jsonl), sent real emails for 2 approved cases via configured SMTP, and logged 3 decision "
        "outcomes (2 human_approved_dispatch, 1 human_rejected_hold) in n8n_outcomes_log.jsonl.",
    )
    pdf.bullet(
        "IMAP Inbox Verification (src/integrations/email_verifier.py):",
        "Verified actual mailbox delivery via imaplib.IMAP4_SSL against INBOX by enquiry_id, confirming both "
        "approved dispatches (<8ec63a79...ethereal.email> and <d3ed1e01...ethereal.email>, UID 2, verified=True).",
    )
    pdf.bullet(
        "Docker Architecture & UI (docker-compose.yml):",
        "Four containers run cleanly (campus_a2a_specialist:8001, campus_helpdesk_backend:8000, "
        "campus_helpdesk_ui:8501, campus_helpdesk_n8n:5678) with .env kept gitignored and .env.example committed.",
    )

    OUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(OUT_PDF))
    print(f"Generated report: {OUT_PDF} ({pdf.page} pages)")

    with pdfplumber.open(str(OUT_PDF)) as doc:
        for i, page in enumerate(doc.pages, start=1):
            img_path = OUT_PDF.parent / f"report_page_{i}.png"
            page.to_image(resolution=200).save(str(img_path))
            print(f"Saved report image: {img_path}")


if __name__ == "__main__":
    build_report()
