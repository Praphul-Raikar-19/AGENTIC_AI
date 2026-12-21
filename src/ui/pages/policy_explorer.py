"""Policy Explorer: governance matrix, section-by-section PDF reader, and Hybrid RAG playground."""

from __future__ import annotations

import httpx
import streamlit as st

from src.ui.shared import (
    BACKEND_URL,
    DOCUMENTS_DIR,
    POLICY_GOVERNANCE_ROWS,
    fetch_document_chunks,
    fetch_documents,
)
from src.ui.visuals import build_policy_sunburst_echarts

with st.container(border=True, key="policy_matrix_card"):
    st.subheader("Circular governance & layered sunburst map", icon=":material/rule:")
    st.caption(
        "The A2A Policy Specialist cross-checks issuing authorities and effective dates to separate "
        "chronological amendments from unresolved inter-office conflicts."
    )
    pm_left, pm_right = st.columns([1.45, 1.0], gap="medium")
    with pm_left:
        st.dataframe(
            POLICY_GOVERNANCE_ROWS,
            hide_index=True,
            alt="Northbridge college policy corpus governance table showing document codes, issuing offices, effective dates, and supersession or conflict links",
        )
    with pm_right:
        st.echarts_chart(
            build_policy_sunburst_echarts(),
            height=290,
            key="policy_sunburst_chart",
            alt="Multi-ring sunburst of college authorities, handbooks, amendments, and conflicts",
        )

with st.container(border=True, key="policy_reader_card"):
    with st.container(horizontal=True, vertical_alignment="center"):
        with st.container(gap=None):
            st.subheader("Interactive policy document reader & index", icon=":material/menu_book:")
            st.caption("Inspect indexed PDF sections with exact page numbers or rebuild the SQLite/NumPy + BM25 index.")
        if st.button("Rebuild RAG index", icon=":material/sync:", type="primary"):
            with st.status("Re-parsing PDFs and recomputing embeddings...", expanded=False) as idx_status:
                try:
                    r = httpx.post(
                        f"{BACKEND_URL}/api/documents/reindex",
                        timeout=60.0,
                        verify=False,
                        trust_env=False,
                    )
                    r.raise_for_status()
                    st.cache_data.clear()
                    idx_status.update(label="Rebuilt Hybrid RAG index cleanly.", state="complete")
                except Exception as exc:
                    idx_status.update(label="Reindex failed", state="error")
                    st.error(f"Failed to rebuild index: {exc}", title="Reindex error")

    docs = fetch_documents(BACKEND_URL)
    if docs:
        docs_rows = [
            {
                "PDF Document": d["source"],
                "Code": d["doc_code"],
                "Issuing Office": d["issued_by"],
                "Effective Date": d["effective_date"],
                "Pages": d["page_count"],
                "Sections": len(d["sections"]),
                "Embedder": d.get("embed_backend", ""),
            }
            for d in docs
        ]
        st.dataframe(
            docs_rows,
            hide_index=True,
            alt="Indexed Northbridge campus policy PDFs with document codes, page counts, section counts, and embedding backend",
        )

        doc_names = [d["source"] for d in docs]
        with st.container(horizontal=True, vertical_alignment="bottom"):
            chosen_doc = st.selectbox("Select document to read sections", doc_names, key="reader_doc_select")
            pdf_file = DOCUMENTS_DIR / chosen_doc
            if pdf_file.exists():
                st.download_button(
                    "Download source PDF",
                    data=pdf_file.read_bytes(),
                    file_name=chosen_doc,
                    mime="application/pdf",
                    icon=":material/picture_as_pdf:",
                )

        chunks = fetch_document_chunks(chosen_doc, BACKEND_URL)
        if chunks:
            for ch in chunks:
                with st.container(border=True):
                    st.markdown(
                        f"**:blue[Page {ch.get('page')}] · {ch.get('section')}** &nbsp; "
                        f":gray-badge[{ch.get('doc_code')}]"
                    )
                    st.write(ch.get("content", ""))
    else:
        st.info("Connect the backend to load indexed campus documents.", title="Document catalog unavailable")

with st.container(border=True, key="rag_playground_card"):
    st.subheader("Hybrid RAG playground (Dense Cosine + BM25 RRF)", icon=":material/search:")
    st.caption(
        "Test retrieval precision directly and adjust the relevance cutoff (`0.45` default used to guard against missing-evidence hallucination)."
    )
    with st.form("rag_test_form", border=False):
        c_q, c_k, c_t = st.columns([2.2, 1.0, 1.1], vertical_alignment="bottom")
        rag_q = c_q.text_input(
            "Search campus rules",
            placeholder="e.g., medical condonation lab attendance or hostel pets",
        )
        top_k = c_k.slider("Top-K passages", min_value=1, max_value=10, value=6)
        min_score = c_t.slider("Relevance threshold", min_value=0.0, max_value=0.90, value=0.35, step=0.05)
        search_btn = st.form_submit_button("Run hybrid search", type="primary", icon=":material/search:")

    if search_btn and rag_q.strip():
        try:
            sr = httpx.get(
                f"{BACKEND_URL}/api/rag/search",
                params={"q": rag_q.strip(), "top_k": top_k, "min_score": min_score},
                timeout=20.0,
                verify=False,
                trust_env=False,
            )
            sr.raise_for_status()
            hits = sr.json()
            if not hits:
                st.warning(
                    f"No passages met the `{min_score:.2f}` relevance threshold — production safety gate triggers human escalation.",
                    title="Empty-evidence gate triggered",
                )
            else:
                for h in hits:
                    with st.container(border=True):
                        st.markdown(
                            f"**{h['source']}** · Page `{h['page']}` · *{h['section']}* · "
                            f":green-badge[Score {h['score']}] · Effective `{h['effective_date']}`"
                        )
                        st.write(h["content"])
        except Exception as exc:
            st.error(f"RAG search failed: {exc}", title="Search error")
