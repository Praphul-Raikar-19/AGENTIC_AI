"""RAG ingestion and hybrid retrieval over campus policy PDFs."""

from src.rag.ingestion import ensure_index_ready, ingest_documents
from src.rag.retriever import CampusRetriever

__all__ = ["ensure_index_ready", "ingest_documents", "CampusRetriever"]
