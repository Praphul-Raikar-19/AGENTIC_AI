"""Run live end-to-end verification across A2A, CrewAI, LangGraph, RAG, and (if active) n8n + IMAP."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.config import get_settings  # noqa: E402
from src.rag.ingestion import ensure_index_ready  # noqa: E402

EVIDENCE_DIR = ROOT / "docs" / "evidence"


def wait_for_health(url: str, timeout_s: float = 30.0) -> dict:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            r = httpx.get(url, timeout=5.0)
            if r.status_code == 200:
                return r.json()
        except Exception:
            pass
        time.sleep(0.75)
    raise RuntimeError(f"Service at {url} did not become healthy within {timeout_s}s.")


def print_banner(title: str) -> None:
    print("\n" + "=" * 76)
    print(title)
    print("=" * 76)


def main() -> None:
    settings = get_settings()
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    ensure_index_ready()

    py = sys.executable
    a2a_proc = None
    backend_proc = None
    log_dir = ROOT / "data" / "runtime"
    log_dir.mkdir(parents=True, exist_ok=True)
    a2a_log = open(log_dir / "a2a_e2e.log", "w", encoding="utf-8")
    backend_log = open(log_dir / "backend_e2e.log", "w", encoding="utf-8")

    # Check if services are already running, otherwise launch them as separate OS processes
    a2a_url = settings.a2a_server_url.rstrip("/")
    backend_url = settings.backend_url.rstrip("/")

    try:
        try:
            httpx.get(f"{a2a_url}/health", timeout=2.0).raise_for_status()
            print(f"[INFO] Reusing running A2A Policy Specialist at {a2a_url}")
        except Exception:
            print(f"[INFO] Launching separate-process A2A Policy Specialist at {a2a_url}...")
            a2a_proc = subprocess.Popen(
                [py, "-m", "src.a2a_specialist.server"],
                cwd=str(ROOT),
                stdout=a2a_log,
                stderr=subprocess.STDOUT,
            )
            wait_for_health(f"{a2a_url}/health", timeout_s=90.0)
            print("[OK] A2A Policy Specialist process is UP.")

        try:
            httpx.get(f"{backend_url}/health", timeout=2.0).raise_for_status()
            print(f"[INFO] Reusing running FastAPI Backend at {backend_url}")
        except Exception:
            print(f"[INFO] Launching FastAPI Backend at {backend_url}...")
            backend_proc = subprocess.Popen(
                [py, "-m", "src.backend.api"],
                cwd=str(ROOT),
                stdout=backend_log,
                stderr=subprocess.STDOUT,
            )
            wait_for_health(f"{backend_url}/health", timeout_s=90.0)
            print("[OK] FastAPI Backend process is UP.")

        health = httpx.get(f"{backend_url}/health", timeout=5.0).json()
        print_banner("SYSTEM HEALTH CHECK")
        print(json.dumps(health, indent=2))

        n8n_active = bool(health.get("n8n_healthy"))
        recipient = settings.test_inbox_email or settings.gmail_user or "test.student@example.com"

        scenarios = [
            {
                "key": "1_library_superseded_amendment",
                "student_name": "Aarav Sharma",
                "query": "How many books can an undergraduate student borrow from the central library, and what is the overdue fine per day?",
                "decision": "approved",
                "staff_name": "Dr. Meera Kulkarni",
                "staff_notes": "Verified LIB/2026/01 supersedes Handbook 2025 Sections 4.1 & 4.2.",
            },
            {
                "key": "2_exam_circular_conflict",
                "student_name": "Diya Nair",
                "query": "I missed regular exam registration due to an accredited semester internship and have 3 backlog papers. Can I get a late fee waiver and take all 3 supplementary exams?",
                "decision": "approved",
                "staff_name": "Prof. R. Subramanian (Dean Academics)",
                "staff_notes": "Inter-office conflict between COE/2026/03 and DA/2026/03B adjudicated in favor of accredited internship concession after mentor verification.",
            },
            {
                "key": "3_attendance_exceptional_reject",
                "student_name": "Rohan Verma",
                "query": "My theory attendance is 67% and lab attendance is 74% due to hospitalization. Can I get medical condonation to appear for exams?",
                "decision": "rejected",
                "staff_name": "Dr. Meera Kulkarni",
                "staff_notes": "Rejected pending Campus Medical Officer countersigned certificate (required within 7 days under AC/2026/02 Section 1) and VC waiver for lab <75%.",
            },
            {
                "key": "4_missing_evidence",
                "student_name": "Sneha Iyer",
                "query": "Are students allowed to keep pets in campus hostel rooms?",
                "decision": None,  # Leave paused in HITL queue for inspection
                "staff_name": "",
                "staff_notes": "",
            },
        ]

        summary_report = []

        for sc in scenarios:
            print_banner(f"SCENARIO {sc['key'].upper()}")
            payload = {
                "student_name": sc["student_name"],
                "student_email": recipient,
                "query": sc["query"],
                "source_channel": "n8n_webhook" if n8n_active else "e2e_demo_script",
            }
            if n8n_active:
                try:
                    resp = httpx.post(
                        f"{backend_url}/api/enquiries/via-n8n",
                        json=payload,
                        timeout=240.0,
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    state = data.get("response", data)
                except Exception as exc:
                    print(f"[WARN] n8n intake failed ({exc}), falling back to direct /api/enquiries")
                    resp = httpx.post(f"{backend_url}/api/enquiries", json=payload, timeout=240.0)
                    resp.raise_for_status()
                    state = resp.json()
            else:
                resp = httpx.post(f"{backend_url}/api/enquiries", json=payload, timeout=240.0)
                resp.raise_for_status()
                state = resp.json()

            enq_id = state["enquiry_id"]
            a2a = state.get("a2a_exchange") or {}
            print(f"Enquiry ID      : {enq_id}")
            print(f"Category        : {state.get('category')}")
            print(f"Route Decision  : {state.get('route_category')}")
            print(f"Workflow Status : {state.get('workflow_status')}")
            print(f"A2A Endpoint    : {a2a.get('endpoint')} | Task ID: {a2a.get('task_id')} | Latency: {a2a.get('latency_ms')} ms")
            print(f"Conflicts Found : {len(state.get('conflicts_detected') or [])}")
            for cf in state.get("conflicts_detected") or []:
                print(f"  - [{cf.get('conflict_type')} | resolved={cf.get('is_resolved')}] {cf.get('doc_a')} vs {cf.get('doc_b')}")
            print(f"Citations ({len(state.get('citations') or [])}):")
            for cit in state.get("citations") or []:
                print(f"  - [{cit.get('source')}, Page {cit.get('page')}, {cit.get('section')}]")
            print(f"Escalation Flags: {state.get('escalation_reasons')}")
            print("\nDraft Response:\n" + "-" * 40)
            print(state.get("draft_response", ""))
            print("-" * 40)

            final_state = state
            if sc["decision"]:
                dec_resp = httpx.post(
                    f"{backend_url}/api/enquiries/{enq_id}/decision",
                    json={
                        "decision": sc["decision"],
                        "staff_name": sc["staff_name"],
                        "staff_notes": sc["staff_notes"],
                    },
                    timeout=90.0,
                )
                dec_resp.raise_for_status()
                final_state = dec_resp.json()
                print(
                    f"\n[HITL RESUME] Decision='{final_state.get('human_decision')}' | "
                    f"Status='{final_state.get('workflow_status')}' | "
                    f"n8n dispatch ok={final_state.get('n8n_dispatch_result', {}).get('ok')}"
                )

                # If approved and Gmail configured + n8n sent email, verify via IMAP!
                if sc["decision"] == "approved" and n8n_active and settings.gmail_app_password:
                    print("[INFO] Waiting 5s for Gmail delivery before IMAP receipt verification...")
                    time.sleep(5.0)
                    ver_resp = httpx.post(
                        f"{backend_url}/api/enquiries/{enq_id}/verify-email",
                        timeout=30.0,
                    )
                    if ver_resp.status_code == 200:
                        ver = ver_resp.json()
                        print(f"[IMAP VERIFICATION] verified={ver.get('verified')} | message_id={ver.get('message_id')}")
                        final_state["email_verification"] = ver

            out_file = EVIDENCE_DIR / f"{sc['key']}.json"
            out_file.write_text(json.dumps(final_state, indent=2, ensure_ascii=False), encoding="utf-8")
            summary_report.append(
                {
                    "scenario": sc["key"],
                    "enquiry_id": enq_id,
                    "route_category": final_state.get("route_category"),
                    "workflow_status": final_state.get("workflow_status"),
                    "a2a_task_id": a2a.get("task_id"),
                    "citations_count": len(final_state.get("citations") or []),
                    "conflicts_count": len(final_state.get("conflicts_detected") or []),
                    "evidence_file": str(out_file.relative_to(ROOT)),
                }
            )

        print_banner("E2E RUN SUMMARY")
        print(json.dumps(summary_report, indent=2))

    finally:
        if backend_proc is not None:
            backend_proc.terminate()
            backend_proc.wait(timeout=5)
        if a2a_proc is not None:
            a2a_proc.terminate()
            a2a_proc.wait(timeout=5)
        a2a_log.close()
        backend_log.close()


if __name__ == "__main__":
    main()
