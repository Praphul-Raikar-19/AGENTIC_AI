"""PDF parsing (pdfplumber), metadata extraction, and SQLite + NumPy vector indexing."""

from __future__ import annotations

import json
import math
import re
import sqlite3
from collections import Counter
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import pdfplumber

from src.config import get_settings

SECTION_PATTERN = re.compile(r"^(Section\s+\d+(?:\.\d+)?\b[^\n]*)", re.IGNORECASE)
HEADER_META_PATTERN = re.compile(
    r"Issued by:\s*([^|]+)\|\s*Effective:\s*(\d{4}-\d{2}-\d{2})"
)
DOC_CODE_PATTERN = re.compile(r"NORTHBRIDGE INSTITUTE OF TECHNOLOGY\s*-\s*(.+)")


def ollama_embed_available(base_url: str, model: str) -> bool:
    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(f"{base_url.rstrip('/')}/api/tags")
            if resp.status_code != 200:
                return False
            models = [m.get("name", "") for m in resp.json().get("models", [])]
            return any(m == model or m.startswith(f"{model}:") for m in models)
    except Exception:
        return False


def embed_texts_ollama(texts: list[str], base_url: str, model: str) -> list[list[float]]:
    base = base_url.rstrip("/")
    with httpx.Client(timeout=120.0) as client:
        try:
            resp = client.post(
                f"{base}/api/embed",
                json={"model": model, "input": texts},
            )
            if resp.status_code == 200 and "embeddings" in resp.json():
                return resp.json()["embeddings"]
        except Exception:
            pass

        vectors: list[list[float]] = []
        for text in texts:
            resp = client.post(
                f"{base}/api/embeddings",
                json={"model": model, "prompt": text},
            )
            resp.raise_for_status()
            vectors.append(resp.json()["embedding"])
        return vectors


def _hashed_ngram_embedding(text: str, dim: int = 384) -> list[float]:
    """Deterministic local dense fallback vector when Ollama embedding endpoint is unreachable."""
    vec = np.zeros(dim, dtype=np.float32)
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    for tok in tokens:
        idx = hash(("w", tok)) % dim
        vec[idx] += 1.0
        if len(tok) >= 3:
            for i in range(len(tok) - 2):
                tri = tok[i : i + 3]
                vec[hash(("c", tri)) % dim] += 0.35
    norm = float(np.linalg.norm(vec))
    if norm > 0:
        vec /= norm
    return vec.tolist()


def compute_embeddings(texts: list[str]) -> tuple[list[list[float]], str]:
    """Embed texts using Ollama nomic-embed-text, falling back cleanly if offline."""
    settings = get_settings()
    if ollama_embed_available(settings.ollama_base_url, settings.ollama_embed_model):
        try:
            vecs = embed_texts_ollama(
                texts, settings.ollama_base_url, settings.ollama_embed_model
            )
            return vecs, f"ollama/{settings.ollama_embed_model}"
        except Exception:
            pass
    return [_hashed_ngram_embedding(t) for t in texts], "local-hashed-ngram-384"


def _clean_page_lines(raw_text: str) -> tuple[str, str, str, list[str]]:
    """Strip PDF header/footer and extract doc_code, issued_by, effective_date."""
    doc_code = ""
    issued_by = ""
    effective_date = ""
    cleaned_lines: list[str] = []

    for line in raw_text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        code_match = DOC_CODE_PATTERN.search(stripped)
        if code_match:
            doc_code = code_match.group(1).strip()
            continue
        meta_match = HEADER_META_PATTERN.search(stripped)
        if meta_match:
            issued_by = meta_match.group(1).strip()
            effective_date = meta_match.group(2).strip()
            continue
        if re.match(r"^.+?\|\s*Page\s+\d+$", stripped):
            continue
        cleaned_lines.append(stripped)

    return doc_code, issued_by, effective_date, cleaned_lines


def parse_pdf_to_section_chunks(pdf_path: Path) -> list[dict[str, Any]]:
    """Parse a campus policy PDF into page- and section-grounded chunks."""
    chunks: list[dict[str, Any]] = []
    with pdfplumber.open(str(pdf_path)) as pdf:
        for page_num, page in enumerate(pdf.pages, start=1):
            raw_text = page.extract_text() or ""
            doc_code, issued_by, effective_date, lines = _clean_page_lines(raw_text)

            current_section = "General Policy"
            buffer: list[str] = []
            sec_counter = 0

            def flush_section():
                nonlocal sec_counter
                text = " ".join(buffer).strip()
                if not text:
                    return
                sec_counter += 1
                chunks.append(
                    {
                        "chunk_id": f"{pdf_path.stem}__p{page_num}__s{sec_counter}",
                        "source": pdf_path.name,
                        "doc_code": doc_code or pdf_path.stem,
                        "issued_by": issued_by or "Campus Administration",
                        "effective_date": effective_date or "2025-08-01",
                        "page": page_num,
                        "section": current_section,
                        "content": f"{current_section}: {text}",
                    }
                )

            for line in lines:
                sec_match = SECTION_PATTERN.match(line)
                if sec_match:
                    flush_section()
                    buffer = []
                    current_section = sec_match.group(1).strip()
                else:
                    buffer.append(line)

            flush_section()

    return chunks


def vector_db_path() -> Path:
    return get_settings().chroma_dir / "campus_rag.sqlite"


def chunks_index_path() -> Path:
    return get_settings().chroma_dir / "chunks_index.json"


def ingest_documents(force_rebuild: bool = True) -> dict[str, Any]:
    """Parse all PDFs in data/documents and persist chunks + embeddings to SQLite + JSON."""
    settings = get_settings()
    pdf_files = sorted(settings.documents_dir.glob("*.pdf"))
    if not pdf_files:
        raise FileNotFoundError(
            f"No PDF documents found in {settings.documents_dir}. "
            "Run data/generate_sample_pdfs.py first."
        )

    all_chunks: list[dict[str, Any]] = []
    for pdf in pdf_files:
        all_chunks.extend(parse_pdf_to_section_chunks(pdf))

    texts = [
        f"[{c['doc_code']} | Effective {c['effective_date']} | {c['issued_by']}] {c['content']}"
        for c in all_chunks
    ]
    embeddings, embed_backend = compute_embeddings(texts)

    db_file = vector_db_path()
    db_file.parent.mkdir(parents=True, exist_ok=True)
    if force_rebuild and db_file.exists():
        db_file.unlink()

    conn = sqlite3.connect(str(db_file))
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS policy_chunks (
                chunk_id TEXT PRIMARY KEY,
                source TEXT NOT NULL,
                doc_code TEXT NOT NULL,
                issued_by TEXT NOT NULL,
                effective_date TEXT NOT NULL,
                page INTEGER NOT NULL,
                section TEXT NOT NULL,
                content TEXT NOT NULL,
                embed_backend TEXT NOT NULL,
                embedding_json TEXT NOT NULL
            )
            """
        )
        conn.executemany(
            """
            INSERT OR REPLACE INTO policy_chunks
            (chunk_id, source, doc_code, issued_by, effective_date, page, section, content, embed_backend, embedding_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    c["chunk_id"],
                    c["source"],
                    c["doc_code"],
                    c["issued_by"],
                    c["effective_date"],
                    c["page"],
                    c["section"],
                    c["content"],
                    embed_backend,
                    json.dumps(vec),
                )
                for c, vec in zip(all_chunks, embeddings)
            ],
        )
        conn.commit()
    finally:
        conn.close()

    chunks_index_path().write_text(
        json.dumps(all_chunks, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    return {
        "documents_indexed": len(pdf_files),
        "chunks_indexed": len(all_chunks),
        "embedding_backend": embed_backend,
        "files": [p.name for p in pdf_files],
    }


def ensure_index_ready() -> dict[str, Any]:
    """Ensure the RAG vector SQLite DB & chunk JSON exist; build if missing."""
    idx_file = chunks_index_path()
    db_file = vector_db_path()
    if idx_file.exists() and db_file.exists():
        chunks = json.loads(idx_file.read_text(encoding="utf-8"))
        return {
            "documents_indexed": len({c["source"] for c in chunks}),
            "chunks_indexed": len(chunks),
            "cached": True,
        }
    return ingest_documents(force_rebuild=True)
