"""Staff HITL Review Workbench: circular conflict comparator, adjudication notes, and A2A proof."""

from __future__ import annotations

import streamlit as st

from src.ui.shared import (
    BACKEND_URL,
    STAFF_NOTE_TEMPLATES,
    case_progress_fraction,
    clear_cached_views,
    export_case_markdown,
    fetch_enquiries,
    render_status_label,
    submit_staff_decision,
)

cases = fetch_enquiries(BACKEND_URL)

if not cases:
    st.info(
        "No student enquiries recorded yet. Submit a preset or custom enquiry in **Enquiry Hub** first.",
        title="Review queue empty",
        icon=":material/inbox:",
    )
else:
    with st.container(border=True):
        with st.container(horizontal=True, vertical_alignment="bottom"):
            search_q = st.text_input(
                "Search enquiries",
                placeholder="Filter by ENQ ID, student name, email, or topic...",
                key="hitl_search",
            )
            status_filter = st.pills(
                "Status filter",
                [
                    "All",
                    "awaiting_human_approval",
                    "approved_dispatched",
                    "approved_dispatch_failed",
                    "rejected_logged",
                ],
                default="All",
                key="hitl_status_filter",
            )

        filtered = [
            c
            for c in cases
            if (status_filter in (None, "All") or c.get("workflow_status") == status_filter)
            and (
                not search_q.strip()
                or search_q.strip().lower()
                in f"{c.get('enquiry_id','')} {c.get('student_name','')} {c.get('student_email','')} {c.get('query','')}".lower()
            )
        ]

    if not filtered:
        st.info(f"No cases match the active filters ({status_filter or 'All'}).", title="No matches")
    else:
        options = {
            f"{c['enquiry_id']} · {c.get('student_name')} · {c.get('workflow_status')} · {c.get('query', '')[:55]}": c["enquiry_id"]
            for c in filtered
        }
        labels = list(options.keys())
        default_idx = 0
        sel_id = st.session_state.get("selected_enquiry_id")
        for idx, lbl in enumerate(labels):
            if options[lbl] == sel_id:
                default_idx = idx
                break

        chosen_label = st.selectbox(
            "Select enquiry case to review",
            labels,
            index=default_idx,
            key="hitl_case_select",
        )
        from src.ui.visuals import render_stage_stepper_circles

        chosen_id = options[chosen_label]
        st.session_state["selected_enquiry_id"] = chosen_id
        case = next((c for c in cases if c["enquiry_id"] == chosen_id), filtered[0])

        frac, stage_label = case_progress_fraction(case)
        render_stage_stepper_circles(case)
        st.progress(frac, text=stage_label)

        left_col, right_col = st.columns([1.18, 1.0], gap="medium")

        with left_col:
            with st.container(border=True, key="hitl_left"):
                with st.container(horizontal=True, vertical_alignment="center"):
                    with st.container(gap=None):
                        st.subheader(f"Case `{case['enquiry_id']}`", icon=":material/assignment_ind:")
                        st.markdown(
                            f"**Student:** {case.get('student_name')} (`{case.get('student_email')}`)  \n"
                            f"**Category:** `{case.get('category')}` · **Route:** `{case.get('route_category')}` · "
                            f"**Channel:** `{case.get('source_channel')}`"
                        )
                    st.markdown(render_status_label(case.get("workflow_status", "")))

                st.markdown(f"**Question:** {case.get('query')}")
                if case.get("escalation_reasons"):
                    st.warning(
                        "\n".join(f"- {r}" for r in case["escalation_reasons"]),
                        title="Escalation triggers",
                    )

                conflicts = case.get("conflicts_detected") or []
                if conflicts:
                    st.markdown("#### Side-by-side circular conflict & amendment comparator")
                    for cf in conflicts:
                        resolved_badge = (
                            ":green-badge[Resolved by date]"
                            if cf.get("is_resolved")
                            else ":red-badge[Unresolved inter-office conflict]"
                        )
                        with st.container(border=True):
                            st.markdown(f"**{cf.get('topic')}** &nbsp; {resolved_badge}")
                            da, db = st.columns(2, border=True)
                            da.markdown("**:blue[Document A]**")
                            da.write(cf.get("doc_a", "N/A"))
                            db.markdown("**:orange[Document B]**")
                            db.write(cf.get("doc_b", "N/A"))
                            st.caption(f"**Rule comparison:** {cf.get('summary')}")
                            if cf.get("resolution_note"):
                                st.caption(f"**Adjudication guidance:** {cf.get('resolution_note')}")

            with st.container(border=True):
                st.subheader("Staff adjudication & n8n dispatch", icon=":material/verified_user:")
                current_status = case.get("workflow_status", "")

                if current_status in ("approved_dispatched", "approved_dispatch_failed", "rejected_logged"):
                    if current_status == "approved_dispatch_failed":
                        n8n_err = (case.get("n8n_dispatch_result") or {}).get("error") or str(
                            case.get("n8n_dispatch_result") or "n8n SMTP dispatch failed"
                        )
                        st.error(
                            f"Approved by **{case.get('staff_reviewer', '')}**, "
                            f"but n8n SMTP dispatch failed:\n\n`{n8n_err}`",
                            title="Email dispatch failed",
                        )
                    else:
                        n8n_resp = (case.get("n8n_dispatch_result") or {}).get("response") or {}
                        msg_id = n8n_resp.get("smtp_message_id", "") if isinstance(n8n_resp, dict) else ""
                        st.success(
                            f"Decision recorded: **{case.get('human_decision', '').upper()}** by "
                            f"**{case.get('staff_reviewer', '')}**.\n\n"
                            f"Staff notes: {case.get('staff_notes') or 'None'}"
                            + (f"\n\nSMTP Message-ID: `{msg_id}`" if msg_id else ""),
                            title="Final staff decision recorded",
                        )
                        if msg_id.endswith("@ethereal.email>"):
                            st.warning(
                                f"Captured in Ethereal sandbox (`{msg_id}`), not delivered to external Gmail.",
                                title="Ethereal sandbox capture",
                            )
                    st.text_area(
                        "Final recorded response",
                        value=case.get("final_response", case.get("draft_response", "")),
                        height=175,
                        disabled=True,
                        key=f"final_ro_{chosen_id}",
                    )
                    with st.container(horizontal=True):
                        st.download_button(
                            "Export Markdown dossier",
                            data=export_case_markdown(case),
                            file_name=f"{chosen_id}_dossier.md",
                            mime="text/markdown",
                            icon=":material/download:",
                        )
                        if st.button("Check IMAP receipt", icon=":material/mark_email_read:", key=f"go_imap_{chosen_id}"):
                            st.session_state["verify_email_select"] = chosen_id
                            st.switch_page("pages/email_n8n.py")
                else:
                    note_pick = st.pills(
                        "Quick staff adjudication note templates",
                        list(STAFF_NOTE_TEMPLATES.keys()),
                        key=f"tmpl_pick_{chosen_id}",
                    )
                    prefill_note = STAFF_NOTE_TEMPLATES.get(note_pick, "") if note_pick else ""

                    with st.form(f"hitl_form_{chosen_id}", border=False):
                        staff_name = st.text_input(
                            "Staff reviewer name",
                            value="Dr. Meera Kulkarni (Academic Staff)",
                        )
                        edited_response = st.text_area(
                            "Response to student (editable before dispatch)",
                            value=case.get("draft_response", ""),
                            height=205,
                        )
                        staff_notes = st.text_input(
                            "Staff adjudication notes / rejection reason",
                            value=prefill_note,
                            placeholder="e.g., Approved internship concession under DA/2026/03B after mentor check.",
                        )
                        with st.container(horizontal=True):
                            approve_btn = st.form_submit_button(
                                "Approve & send email via n8n",
                                type="primary",
                                icon=":material/check_circle:",
                            )
                            reject_btn = st.form_submit_button(
                                "Reject & hold (log to n8n)",
                                icon=":material/cancel:",
                            )

                    if approve_btn or reject_btn:
                        decision = "approved" if approve_btn else "rejected"
                        with st.spinner(f"Resuming LangGraph checkpoint and notifying n8n ({decision})..."):
                            try:
                                submit_staff_decision(
                                    enquiry_id=chosen_id,
                                    decision=decision,
                                    staff_name=staff_name.strip(),
                                    staff_notes=staff_notes.strip(),
                                    edited_response=edited_response,
                                )
                                clear_cached_views()
                                st.toast(f"Case {chosen_id} -> {decision}", icon=":material/check_circle:")
                                st.rerun()
                            except Exception as exc:
                                st.error(f"Decision submission failed: {exc}", title="HITL error")

        with right_col:
            with st.container(border=True, key="hitl_right"):
                st.subheader("RAG grounding & cited passages", icon=":material/menu_book:")
                passages = case.get("retrieved_passages") or []
                if passages:
                    p_rows = [
                        {
                            "Source PDF": p.get("source"),
                            "Page": p.get("page"),
                            "Section": p.get("section"),
                            "Date": p.get("effective_date"),
                            "Relevance": float(p.get("score") or 0.0),
                        }
                        for p in passages
                    ]
                    st.dataframe(
                        p_rows,
                        hide_index=True,
                        column_config={
                            "Page": st.column_config.NumberColumn("Pg", format="%d"),
                            "Relevance": st.column_config.ProgressColumn(
                                "Score", min_value=0.0, max_value=1.0, format="%.3f"
                            ),
                        },
                        alt="Retrieved campus policy chunks with page, section, date, and relevance bar",
                    )
                    for i, p in enumerate(passages, start=1):
                        exp = st.expander(
                            f"[{i}] {p.get('source')} (p.{p.get('page')}, {p.get('section')})",
                            on_change="rerun",
                        )
                        if exp.open:
                            with exp:
                                st.caption(
                                    f"Code: `{p.get('doc_code')}` · Authority: `{p.get('issued_by')}` · Effective: `{p.get('effective_date')}`"
                                )
                                st.write(p.get("content", ""))
                else:
                    st.info(
                        "Zero passages cleared the relevance threshold — escalated safely with zero hallucination.",
                        title="Missing policy evidence",
                    )

            with st.container(border=True):
                st.subheader("A2A protocol exchange & LangGraph trace", icon=":material/hub:")
                a2a_ex = case.get("a2a_exchange") or {}
                if a2a_ex:
                    st.table(
                        {
                            ":material/dns: Endpoint": a2a_ex.get("endpoint", ""),
                            ":material/badge: Agent Card": a2a_ex.get("agent_card_name", ""),
                            ":material/fingerprint: Task ID": a2a_ex.get("task_id", ""),
                            ":material/verified: Protocol Status": a2a_ex.get("status", ""),
                            ":material/speed: Latency": f"{a2a_ex.get('latency_ms', '')} ms",
                        },
                        border="horizontal",
                        width="content",
                        alt="Summary metadata for the A2A JSON-RPC exchange with the Policy Specialist",
                    )
                    req_exp = st.expander("Inspect raw A2A JSON-RPC payload", on_change="rerun")
                    if req_exp.open:
                        with req_exp:
                            st.markdown("**Agent Card**")
                            st.json(a2a_ex.get("agent_card_raw", {}))
                            st.markdown("**JSON-RPC Request**")
                            st.json(a2a_ex.get("request_payload", {}))
                            st.markdown("**JSON-RPC Response**")
                            st.json(a2a_ex.get("response_payload", {}))

                trace = case.get("trace_events") or []
                if trace:
                    t_rows = [
                        {
                            "Node": t.get("node"),
                            "Summary": t.get("summary"),
                            "Timestamp": t.get("timestamp", "")[:19],
                        }
                        for t in trace
                    ]
                    st.dataframe(
                        t_rows,
                        hide_index=True,
                        alt="Chronological LangGraph workflow node execution trace",
                    )
