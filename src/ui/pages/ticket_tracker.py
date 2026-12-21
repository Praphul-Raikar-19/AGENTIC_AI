"""Student & Staff Ticket Tracker with interactive side-drawer inspector and CSV exports."""

from __future__ import annotations

import streamlit as st

from src.ui.shared import (
    BACKEND_URL,
    export_cases_csv,
    fetch_enquiries,
    pretty_status_text,
    render_case_drawer,
)

cases = fetch_enquiries(BACKEND_URL)

with st.container(border=True, key="tracker_shell"):
    st.subheader("Ticket tracking & follow-up explorer", icon=":material/track_changes:")
    st.caption(
        "Track every student enquiry from webhook intake to IMAP delivery, inspect full A2A/RAG proof "
        "in a side drawer, or export filtered records for project audit."
    )

    if not cases:
        st.info("No enquiries recorded yet. Submit a test enquiry in Enquiry Hub.", title="No tickets")
    else:
        all_cats = sorted({(c.get("category") or "uncategorized").title() for c in cases})
        with st.container(horizontal=True, vertical_alignment="bottom"):
            q_search = st.text_input(
                "Search tickets",
                placeholder="Search ENQ ID, student name, email, or keywords...",
                key="tracker_search",
            )
            cat_filter = st.pills(
                "Filter categories",
                all_cats,
                selection_mode="multi",
                key="tracker_cats",
            )
            status_filter = st.pills(
                "Filter statuses",
                ["Awaiting Staff Approval", "Approved & Dispatched", "Rejected & Logged", "Dispatch Failed"],
                selection_mode="multi",
                key="tracker_statuses",
            )

        filtered = []
        for c in cases:
            cat_title = (c.get("category") or "uncategorized").title()
            st_text = pretty_status_text(c.get("workflow_status", ""))
            blob = f"{c.get('enquiry_id','')} {c.get('student_name','')} {c.get('student_email','')} {c.get('query','')}".lower()
            if cat_filter and cat_title not in cat_filter:
                continue
            if status_filter and st_text not in status_filter:
                continue
            if q_search.strip() and q_search.strip().lower() not in blob:
                continue
            filtered.append(c)

        st.caption(f"Showing **{len(filtered)}** of **{len(cases)}** enquiries")

        if filtered:
            table_rows = []
            for c in filtered:
                confs = c.get("conflicts_detected") or []
                cits = c.get("citations") or []
                a2a = c.get("a2a_exchange") or {}
                ver = c.get("email_verification") or {}
                tags = []
                if any(not cf.get("is_resolved", True) for cf in confs):
                    tags.append("Conflict")
                elif confs:
                    tags.append("Amendment")
                if not cits:
                    tags.append("Missing Evidence")
                if ver.get("verified"):
                    tags.append("IMAP Verified")

                table_rows.append(
                    {
                        "Action": ":material/visibility: Inspect",
                        "Enquiry ID": c.get("enquiry_id", ""),
                        "Student": c.get("student_name", ""),
                        "Email": c.get("student_email", ""),
                        "Category": (c.get("category") or "").replace("_", " ").title(),
                        "Status": pretty_status_text(c.get("workflow_status", "")),
                        "Flags": tags or ["Standard"],
                        "Citations": len(cits),
                        "A2A (ms)": round(float(a2a.get("latency_ms") or 0.0), 1),
                        "Query": (c.get("query") or "")[:90],
                    }
                )

            def on_inspect_row() -> None:
                click = st.session_state.get("tracker_table_action")
                if click is not None:
                    row_idx = click["row"] if isinstance(click, dict) else getattr(click, "row", None)
                    if row_idx is not None and 0 <= row_idx < len(filtered):
                        st.session_state["tracker_drawer_case_id"] = filtered[row_idx]["enquiry_id"]

            st.dataframe(
                table_rows,
                hide_index=True,
                key="tracker_table_grid",
                column_config={
                    "Action": st.column_config.ButtonColumn(
                        "Inspect",
                        key="tracker_table_action",
                        on_click=on_inspect_row,
                        type="tertiary",
                    ),
                    "Flags": st.column_config.MultiselectColumn(
                        "Flags",
                        options=["Conflict", "Amendment", "Missing Evidence", "IMAP Verified", "Standard"],
                        color="auto",
                    ),
                    "Citations": st.column_config.NumberColumn("Cites", format="%d"),
                    "A2A (ms)": st.column_config.NumberColumn("A2A ms", format="%.1f"),
                },
                alt="Interactive campus helpdesk ticket tracker with inspect drawer actions and governance tags",
            )

            with st.container(horizontal=True, horizontal_alignment="right"):
                st.download_button(
                    "Export filtered tickets (CSV)",
                    data=export_cases_csv(filtered),
                    file_name="campus_helpdesk_tickets.csv",
                    mime="text/csv",
                    icon=":material/download:",
                    type="primary",
                )

            if drawer_id := st.session_state.pop("tracker_drawer_case_id", None):
                target = next((item for item in cases if item.get("enquiry_id") == drawer_id), None)
                if target:
                    render_case_drawer(target)
