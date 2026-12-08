"""Hybrid RAG retriever combining SQLite/NumPy dense cosine similarity and BM25."""

from __future__ import annotations

import json
import re
import sqlite3
from typing import Any

import numpy as np
from rank_bm25 import BM25Okapi

from src.models import RetrievedPassage
from src.rag.ingestion import (
    _hashed_ngram_embedding,
    embed_texts_ollama,
    ensure_index_ready,
    ollama_embed_available,
    vector_db_path,
)
from src.config import get_settings


STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "could", "do", "does",
    "due", "for", "from", "get", "have", "how", "i", "if", "in", "into", "is", "it",
    "many", "may", "my", "no", "not", "of", "on", "or", "per", "policy", "policies",
    "rule", "rules", "student", "students", "take", "that", "the", "their", "this",
    "to", "up", "was", "what", "when", "where", "which", "who", "will", "with", "all",
    "allowed", "campus", "college",
})


def _tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOPWORDS and len(t) > 1]


class CampusRetriever:
    """Retrieves relevant campus rule chunks with full source/page/section citations."""

    def __init__(self):
        ensure_index_ready()
        self.settings = get_settings()
        self._chunks: list[dict[str, Any]] = []
        self._embed_backend: str = ""
        self._matrix: np.ndarray | None = None
        self._load_from_sqlite()

        self._chunk_by_id = {c["chunk_id"]: c for c in self._chunks}
        corpus_tokens = [
            _tokenize(f"{c['source']} {c['doc_code']} {c['section']} {c['content']}")
            for c in self._chunks
        ]
        self._bm25 = BM25Okapi(corpus_tokens)

    def _load_from_sqlite(self) -> None:
        conn = sqlite3.connect(str(vector_db_path()))
        try:
            rows = conn.execute(
                """
                SELECT chunk_id, source, doc_code, issued_by, effective_date,
                       page, section, content, embed_backend, embedding_json
                FROM policy_chunks
                ORDER BY source, page, chunk_id
                """
            ).fetchall()
        finally:
            conn.close()

        vecs: list[list[float]] = []
        for row in rows:
            (
                chunk_id,
                source,
                doc_code,
                issued_by,
                effective_date,
                page,
                section,
                content,
                embed_backend,
                embedding_json,
            ) = row
            self._chunks.append(
                {
                    "chunk_id": chunk_id,
                    "source": source,
                    "doc_code": doc_code,
                    "issued_by": issued_by,
                    "effective_date": effective_date,
                    "page": int(page),
                    "section": section,
                    "content": content,
                }
            )
            self._embed_backend = embed_backend
            vecs.append(json.loads(embedding_json))

        if vecs:
            mat = np.array(vecs, dtype=np.float32)
            norms = np.linalg.norm(mat, axis=1, keepdims=True)
            norms[norms == 0] = 1.0
            self._matrix = mat / norms

    def _embed_query(self, query: str) -> np.ndarray | None:
        if self._matrix is None:
            return None
        if self._embed_backend.startswith("ollama/"):
            model = self._embed_backend.split("/", 1)[1]
            if ollama_embed_available(self.settings.ollama_base_url, model):
                try:
                    vec = np.array(
                        embed_texts_ollama([query], self.settings.ollama_base_url, model)[0],
                        dtype=np.float32,
                    )
                    norm = float(np.linalg.norm(vec))
                    return vec / norm if norm > 0 else vec
                except Exception:
                    return None
            return None
        vec = np.array(_hashed_ngram_embedding(query, dim=self._matrix.shape[1]), dtype=np.float32)
        norm = float(np.linalg.norm(vec))
        return vec / norm if norm > 0 else vec

    def list_documents(self) -> list[dict[str, Any]]:
        by_source: dict[str, dict[str, Any]] = {}
        for c in self._chunks:
            src = c["source"]
            if src not in by_source:
                by_source[src] = {
                    "source": src,
                    "doc_code": c["doc_code"],
                    "issued_by": c["issued_by"],
                    "effective_date": c["effective_date"],
                    "pages": set(),
                    "sections": [],
                }
            by_source[src]["pages"].add(c["page"])
            by_source[src]["sections"].append(f"p.{c['page']} {c['section']}")

        result = []
        for item in by_source.values():
            result.append(
                {
                    "source": item["source"],
                    "doc_code": item["doc_code"],
                    "issued_by": item["issued_by"],
                    "effective_date": item["effective_date"],
                    "page_count": len(item["pages"]),
                    "sections": item["sections"],
                    "embed_backend": self._embed_backend,
                }
            )
        return sorted(result, key=lambda x: x["source"])

    def retrieve(
        self, query: str, top_k: int = 6, min_score: float = 0.45
    ) -> list[RetrievedPassage]:
        """Hybrid Reciprocal Rank Fusion over Dense Vector Cosine + BM25 sparse search."""
        if not self._chunks:
            return []

        query_tokens = _tokenize(query)
        bm25_scores = self._bm25.get_scores(query_tokens) if query_tokens else [0.0] * len(self._chunks)
        bm25_ranked = sorted(
            enumerate(bm25_scores), key=lambda pair: pair[1], reverse=True
        )

        rrf_scores: dict[str, float] = {}
        dense_sims_map: dict[str, float] = {}
        bm25_norm_map: dict[str, float] = {}

        max_bm25 = max((s for _, s in bm25_ranked), default=0.0)
        denom_bm25 = max(max_bm25, 4.0)
        for rank, (idx, score) in enumerate(bm25_ranked[: max(top_k * 2, 10)], start=1):
            if score <= 1.2:
                continue
            cid = self._chunks[idx]["chunk_id"]
            norm_s = float(score / denom_bm25)
            bm25_norm_map[cid] = norm_s
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + 1.0 / (20 + rank)

        q_vec = self._embed_query(query)
        if q_vec is not None and self._matrix is not None and q_vec.shape[0] == self._matrix.shape[1]:
            sims = self._matrix @ q_vec
            dense_ranked = np.argsort(-sims)
            for rank, idx in enumerate(dense_ranked[: max(top_k * 2, 10)], start=1):
                sim = float(sims[int(idx)])
                if sim < 0.50:
                    continue
                cid = self._chunks[int(idx)]["chunk_id"]
                dense_sims_map[cid] = sim
                rrf_scores[cid] = rrf_scores.get(cid, 0.0) + 1.0 / (20 + rank)

        ranked_ids = sorted(
            rrf_scores.keys(), key=lambda cid: rrf_scores[cid], reverse=True
        )

        passages: list[RetrievedPassage] = []
        for cid in ranked_ids[:top_k]:
            chunk = self._chunk_by_id[cid]
            dense_s = dense_sims_map.get(cid, 0.0)
            bm25_s = bm25_norm_map.get(cid, 0.0)
            if q_vec is not None and dense_s < 0.50 and bm25_s < 0.55:
                continue
            combined_score = round(
                0.65 * dense_s + 0.35 * bm25_s if q_vec is not None else bm25_s,
                4,
            )
            if combined_score < min_score:
                continue
            passages.append(
                RetrievedPassage(
                    chunk_id=cid,
                    source=chunk["source"],
                    doc_code=chunk["doc_code"],
                    issued_by=chunk["issued_by"],
                    effective_date=chunk["effective_date"],
                    page=int(chunk["page"]),
                    section=chunk["section"],
                    content=chunk["content"],
                    score=combined_score,
                )
            )
        return passages
