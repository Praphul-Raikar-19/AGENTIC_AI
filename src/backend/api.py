"""FastAPI backend API for Campus Helpdesk MAS (n8n intake, HITL review, RAG, IMAP)."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
import json
import logging
from typing import Any

import httpx
import uvicorn
from fastapi import FastAPI, HTTPException, Query

from src.config import get_settings
from src.graph.store import get_case_state, list_cases, save_case_state
from src.graph.workflow import resume_enquiry_workflow, start_enquiry_workflow
from src.integrations.email_verifier import verify_email_receipt
from src.integrations.n8n_client import (
    read_n8n_audit_logs,
    trigger_n8n_enquiry_webhook,
)
from src.models import EnquiryInput, StaffDecisionRequest
from src.rag.ingestion import chunks_index_path, ensure_index_ready, ingest_documents
from src.rag.retriever import CampusRetriever

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("campus_backend")


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_index_ready()
    app.state.http_client = httpx.AsyncClient(timeout=2.0)
    try:
        yield
    finally:
        await app.state.http_client.aclose()


app = FastAPI(
    title="Campus Helpdesk Multi-Agent RAG Backend",
    version="1.0.0",
    description="LangGraph + CrewAI + A2A + n8n Campus Helpdesk Assistant API",
    lifespan=lifespan,
)


async def _probe_json(client: httpx.AsyncClient, url: str, timeout_s: float) -> tuple[bool, dict[str, Any]]:
    try:
        resp = await client.get(url, timeout=timeout_s)
        if resp.status_code == 200:
            try:
                return True, resp.json()
            except Exception:
                return True, {}
        return False, {"status_code": resp.status_code}
    except Exception as exc:
        return False, {"error": str(exc) or type(exc).__name__}


@app.get("/health")
async def health() -> dict[str, Any]:
    settings = get_settings()
    client: httpx.AsyncClient = app.state.http_client
    (a2a_ok, a2a_info), (n8n_ok, _) = await asyncio.gather(
        _probe_json(client, f"{settings.a2a_server_url.rstrip('/')}/health", timeout_s=1.5),
        _probe_json(client, f"{settings.n8n_base_url.rstrip('/')}/healthz", timeout_s=0.4),
    )

    docs_count = 0
    idx_file = chunks_index_path()
    if idx_file.exists():
        chunks = json.loads(idx_file.read_text(encoding="utf-8"))
        docs_count = len({c["source"] for c in chunks})

    smtp_host = (settings.smtp_host or "").strip()
    smtp_user = (settings.gmail_user or "").strip()
    smtp_pass = (settings.gmail_app_password or "").strip()
    return {
        "status": "ok",
        "backend_url": settings.backend_url,
        "a2a_specialist_healthy": a2a_ok,
        "a2a_specialist_info": a2a_info,
        "n8n_healthy": n8n_ok,
        "documents_indexed": docs_count,
        "llm_provider": settings.llm_provider,
        "llm_model": settings.ollama_model if settings.llm_provider == "ollama" else settings.openai_model,
        "smtp_host": smtp_host,
        "smtp_user": smtp_user,
        "smtp_is_sandbox": "ethereal.email" in smtp_host.lower(),
        "smtp_configured": bool(smtp_user and smtp_pass and "your_" not in smtp_user and "your_" not in smtp_pass),
    }


@app.post("/api/enquiries")
def submit_enquiry(payload: EnquiryInput) -> dict[str, Any]:
    """Run LangGraph + CrewAI + A2A workflow for an incoming student enquiry."""
    try:
        state = start_enquiry_workflow(
            student_name=payload.student_name,
            student_email=payload.student_email,
            query=payload.query,
            source_channel=payload.source_channel,
            enquiry_id=payload.enquiry_id,
        )
        return state
    except Exception as exc:
        logger.exception("Error processing enquiry")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/enquiries/via-n8n")
def submit_enquiry_via_n8n(payload: EnquiryInput) -> dict[str, Any]:
    """Trigger enquiry through the n8n intake webhook (n8n -> /api/enquiries -> n8n log)."""
    req_data = payload.model_dump()
    req_data["source_channel"] = "n8n_webhook"
    n8n_res = trigger_n8n_enquiry_webhook(req_data)
    if not n8n_res.get("ok"):
        raise HTTPException(
            status_code=502,
            detail=f"n8n webhook call failed: {n8n_res}",
        )
    return n8n_res


@app.get("/api/enquiries")
def get_all_enquiries(status: str | None = Query(default=None)) -> list[dict[str, Any]]:
    return list_cases(status_filter=status)


@app.get("/api/enquiries/{enquiry_id}")
def get_enquiry_detail(enquiry_id: str) -> dict[str, Any]:
    state = get_case_state(enquiry_id)
    if not state:
        raise HTTPException(status_code=404, detail=f"Enquiry '{enquiry_id}' not found.")
    return state


@app.post("/api/enquiries/{enquiry_id}/decision")
def submit_staff_decision(enquiry_id: str, body: StaffDecisionRequest) -> dict[str, Any]:
    """Resume HITL LangGraph checkpoint with staff approve/reject decision and trigger n8n."""
    try:
        state = resume_enquiry_workflow(
            enquiry_id=enquiry_id,
            decision=body.decision,
            staff_name=body.staff_name,
            staff_notes=body.staff_notes,
            edited_response=body.edited_response,
        )
        return state
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Error resuming enquiry decision")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/enquiries/{enquiry_id}/verify-email")
def verify_enquiry_email_receipt(enquiry_id: str) -> dict[str, Any]:
    """Check real recipient inbox via IMAP SSL to confirm email delivery."""
    state = get_case_state(enquiry_id)
    if not state:
        raise HTTPException(status_code=404, detail=f"Enquiry '{enquiry_id}' not found.")

    verification = verify_email_receipt(enquiry_id)
    ver_dict = verification.model_dump()
    state["email_verification"] = ver_dict
    trace = list(state.get("trace_events") or [])
    trace.append(
        {
            "timestamp": verification.date_header or "",
            "node": "imap_receipt_verification",
            "summary": (
                f"IMAP inbox receipt verified (Message-ID={verification.message_id})"
                if verification.verified
                else f"IMAP inbox receipt not verified: {verification.error}"
            ),
            "details": ver_dict,
        }
    )
    state["trace_events"] = trace
    save_case_state(state)
    return ver_dict


@app.get("/api/documents")
def get_documents() -> list[dict[str, Any]]:
    return CampusRetriever().list_documents()


@app.get("/api/documents/{source}/chunks")
def get_document_chunks(source: str) -> list[dict[str, Any]]:
    """Return ordered page/section chunks for a verified policy document."""
    idx_file = chunks_index_path()
    if not idx_file.exists():
        raise HTTPException(status_code=404, detail="Chunk index not initialized.")
    chunks = json.loads(idx_file.read_text(encoding="utf-8"))
    matched = [c for c in chunks if c.get("source") == source]
    if not matched:
        raise HTTPException(status_code=404, detail=f"Document '{source}' not found in index.")
    matched.sort(key=lambda item: (int(item.get("page", 0)), str(item.get("chunk_id", ""))))
    return matched


@app.post("/api/documents/reindex")
def reindex_documents() -> dict[str, Any]:
    return ingest_documents(force_rebuild=True)


@app.get("/api/rag/search")
def search_rag(
    q: str = Query(..., min_length=2),
    top_k: int = Query(default=6, ge=1, le=12),
    min_score: float = Query(default=0.35, ge=0.0, le=1.0),
) -> list[dict[str, Any]]:
    passages = CampusRetriever().retrieve(q, top_k=top_k, min_score=min_score)
    return [p.model_dump() for p in passages]


@app.get("/api/n8n/logs")
def get_n8n_logs() -> dict[str, Any]:
    return read_n8n_audit_logs()


def main() -> None:
    settings = get_settings()
    uvicorn.run(
        "src.backend.api:app",
        host=settings.backend_host,
        port=settings.backend_port,
        reload=False,
    )


if __name__ == "__main__":
    main()
