"""Generate clean PNG and SVG architecture workflow diagrams in docs/."""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.agents.runtime_env import configure_runtime_env

configure_runtime_env()

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

DOCS_DIR = Path(__file__).resolve().parent.parent / "docs"


def draw_box(ax, x, y, w, h, title, subtitle, facecolor, edgecolor="#1E293B", title_color="#0F172A"):
    box = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.12,rounding_size=0.18",
        facecolor=facecolor,
        edgecolor=edgecolor,
        linewidth=1.6,
    )
    ax.add_patch(box)
    ax.text(
        x + w / 2,
        y + h * 0.65,
        title,
        ha="center",
        va="center",
        fontsize=9.5,
        fontweight="bold",
        color=title_color,
    )
    if subtitle:
        ax.text(
            x + w / 2,
            y + h * 0.30,
            subtitle,
            ha="center",
            va="center",
            fontsize=7.6,
            color="#334155",
        )


def draw_arrow(ax, x1, y1, x2, y2, label="", color="#334155", rad=0.0):
    arrow = FancyArrowPatch(
        (x1, y1),
        (x2, y2),
        arrowstyle="-|>,head_length=6,head_width=3.5",
        color=color,
        linewidth=1.5,
        connectionstyle=f"arc3,rad={rad}",
    )
    ax.add_patch(arrow)
    if label:
        mx = (x1 + x2) / 2
        my = (y1 + y2) / 2 + (0.18 if abs(y1 - y2) < 0.2 else 0.0)
        ax.text(
            mx,
            my,
            label,
            ha="center",
            va="center",
            fontsize=7.3,
            fontweight="bold",
            color=color,
            bbox=dict(boxstyle="round,pad=0.18", facecolor="white", edgecolor="none", alpha=0.88),
        )


def main() -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(15, 9.2), dpi=200)
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 10)
    ax.axis("off")

    ax.text(
        8.0,
        9.55,
        "Campus Helpdesk Assistant - Multi-Agent RAG, A2A, LangGraph & n8n Architecture",
        ha="center",
        va="center",
        fontsize=13,
        fontweight="bold",
        color="#0F172A",
    )

    # Row 1: Intake & CrewAI + A2A (comfortable spacing so labels never overlap boxes)
    draw_box(
        ax, 0.3, 7.45, 2.3, 1.25,
        "Student / Streamlit UI",
        "Submits enquiry\n(Attendance/Exam/Fee/Lib)",
        "#EFF6FF", "#1D4ED8",
    )
    draw_box(
        ax, 3.6, 7.45, 2.6, 1.25,
        "n8n Intake Webhook",
        "POST /webhook/campus-enquiry\nInvokes FastAPI & logs JSONL",
        "#FFF7ED", "#EA580C",
    )
    draw_box(
        ax, 7.7, 7.45, 2.7, 1.25,
        "1. CrewAI Enquiry Agent",
        "LangGraph enquiry_node\nClassifies & runs Hybrid RAG",
        "#F0FDF4", "#15803D",
    )
    draw_box(
        ax, 11.6, 7.45, 4.1, 1.25,
        "2. A2A Policy Specialist (Port 8001)",
        "Separate Process | a2a-sdk JSON-RPC\nCrewAI Specialist + Circular Conflict Check",
        "#FAF5FF", "#7E22CE",
    )

    draw_arrow(ax, 2.72, 8.07, 3.48, 8.07, "Trigger")
    draw_arrow(ax, 6.32, 8.07, 7.58, 8.07, "POST /api/enquiries")
    draw_arrow(ax, 10.52, 8.07, 11.48, 8.07, "A2A HTTP")

    # Knowledge Base cylinder/box under Enquiry & A2A (positioned neatly on the right)
    draw_box(
        ax, 10.7, 5.0, 4.8, 1.25,
        "Hybrid RAG Policy Knowledge Base",
        "6 College PDFs -> pdfplumber + nomic-embed-text\nSQLite Vector Cosine + BM25 RRF (Page & Section)",
        "#ECFEFF", "#0E7490",
    )
    draw_arrow(ax, 9.4, 7.33, 11.3, 6.37, "Retrieve", color="#0E7490")
    draw_arrow(ax, 13.7, 7.33, 13.7, 6.37, "Cross-check", color="#0E7490")

    # Row 2: Reviewer + Conditional Routing (on the left/center, clear of Retrieve arrow)
    draw_box(
        ax, 3.3, 5.0, 3.5, 1.25,
        "3. CrewAI Response Reviewer",
        "LangGraph reviewer_node\nAudits citations, conflicts & grounding",
        "#F0FDF4", "#15803D",
    )
    draw_arrow(ax, 11.55, 7.45, 6.9, 5.85, "A2A Analysis + Citations", color="#7E22CE", rad=0.14)

    # Conditional Branches
    draw_box(
        ax, 0.3, 2.9, 3.2, 1.2,
        "Escalation: Conflict / Missing",
        "Unresolved circular conflict\nor missing policy evidence",
        "#FEF2F2", "#DC2626",
    )
    draw_box(
        ax, 3.9, 2.9, 3.1, 1.2,
        "Escalation: Exceptional Case",
        "Medical condonation <70%, lab\ndetention, fee waiver/refund",
        "#FFFBEB", "#D97706",
    )
    draw_box(
        ax, 7.4, 2.9, 3.0, 1.2,
        "Standard Grounded Match",
        "Clear policy or resolved\ntemporal circular amendment",
        "#ECFDF5", "#059669",
    )

    draw_arrow(ax, 4.3, 4.88, 2.0, 4.22, "Conflict/Missing", color="#DC2626")
    draw_arrow(ax, 5.15, 4.88, 5.45, 4.22, "Exceptional", color="#D97706")
    draw_arrow(ax, 6.1, 4.88, 8.8, 4.22, "Verified", color="#059669")

    # HITL Node
    draw_box(
        ax, 3.1, 0.85, 4.1, 1.3,
        "LangGraph HITL Interrupt (Staff Gate)",
        "SqliteSaver Checkpoint + Streamlit Queue\nStaff reviews A2A/RAG, edits, Approves or Rejects",
        "#EFF6FF", "#1D4ED8",
    )
    draw_arrow(ax, 1.9, 2.78, 4.0, 2.27, "Mandatory", color="#DC2626")
    draw_arrow(ax, 5.4, 2.78, 5.3, 2.27, "Mandatory", color="#D97706")
    draw_arrow(ax, 8.7, 2.78, 6.6, 2.27, "Sign-off", color="#059669")

    # n8n Decision & Email + IMAP Verification
    draw_box(
        ax, 8.9, 0.85, 3.1, 1.3,
        "n8n Decision & SMTP Node",
        "Logs outcome JSONL; sends real\nGmail SMTP if Approved",
        "#FFF7ED", "#EA580C",
    )
    draw_box(
        ax, 13.3, 0.85, 2.4, 1.3,
        "IMAP Inbox Verifier",
        "Checks Gmail INBOX\nMessage-ID & Body",
        "#F0FDF4", "#15803D",
    )

    draw_arrow(ax, 7.32, 1.5, 8.78, 1.5, "Resume (Approve/Reject)", color="#1D4ED8")
    draw_arrow(ax, 12.12, 1.5, 13.18, 1.5, "Verify Receipt", color="#15803D")

    plt.tight_layout()
    png_path = DOCS_DIR / "workflow_diagram.png"
    svg_path = DOCS_DIR / "workflow_diagram.svg"
    fig.savefig(png_path, dpi=200, bbox_inches="tight")
    fig.savefig(svg_path, bbox_inches="tight")
    plt.close(fig)
    print(f"Generated diagrams: {png_path} and {svg_path}")


if __name__ == "__main__":
    main()
