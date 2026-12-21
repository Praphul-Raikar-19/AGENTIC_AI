"""Email & n8n Tools: live Gmail/SMTP status, IMAP INBOX receipt verifier, and n8n webhook logs."""

from __future__ import annotations

import json

import streamlit as st

from src.ui.shared import (
    BACKEND_URL,
    N8N_UI_URL,
    clear_cached_views,
    fetch_enquiries,
    fetch_health,
    fetch_n8n_logs,
    verify_enquiry_imap,
)

health = fetch_health()
cases = fetch_enquiries(BACKEND_URL)
logs = fetch_n8n_logs(BACKEND_URL)

# Integration control strip
with st.container(key="n8n_tools_grid"):
    with st.grid(3, gap="medium"):
        with st.container(border=True, height="stretch"):
            st.markdown("**:blue[:material/webhook:] n8n Workflow Engine**")
            n8n_up = bool(health.get("n8n_healthy"))
            st.markdown(":green-badge[Online · :5678]" if n8n_up else ":red-badge[Offline]")
            st.caption("Handles `POST /webhook/campus-enquiry` intake & `POST /webhook/campus-decision` email routing.")
            st.space("stretch")
            st.link_button("Open n8n editor", N8N_UI_URL, icon=":material/open_in_new:", width="stretch")

        with st.container(border=True, height="stretch"):
            st.markdown("**:orange[:material/outgoing_mail:] Outbound SMTP Transport**")
            smtp_host = health.get("smtp_host", "unconfigured")
            smtp_user = health.get("smtp_user", "unset")
            is_sandbox = bool(health.get("smtp_is_sandbox"))
            st.markdown(
                ":orange-badge[Ethereal Sandbox]"
                if is_sandbox
                else (":green-badge[Gmail SMTP Live]" if health.get("smtp_configured") else ":red-badge[Unconfigured]")
            )
            st.caption(f"Host: `{smtp_host}`  \nSender: `{smtp_user}`")

        with st.container(border=True, height="stretch"):
            st.markdown("**:green[:material/mark_email_read:] IMAP Receipt Proof (`:993`)**")
            verified_count = sum(1 for c in cases if (c.get("email_verification") or {}).get("verified"))
            dispatched_count = sum(1 for c in cases if c.get("workflow_status") == "approved_dispatched")
            st.markdown(f":blue-badge[{verified_count} / {dispatched_count} verified in INBOX]")
            st.caption("Connects via `imaplib.IMAP4_SSL` directly to confirm physical mail arrival beyond node logs.")

with st.container(border=True):
    st.subheader("Verify real mailbox receipt (IMAP SSL)", icon=":material/mark_email_read:")
    dispatched = [c for c in cases if c.get("workflow_status") == "approved_dispatched"]
    check_pool = dispatched or cases
    if not check_pool:
        st.info("No enquiries processed yet. Approve a case in **Staff HITL Review** to test email verification.")
    else:
        ids = [c["enquiry_id"] for c in check_pool]
        if st.session_state.get("verify_email_select") not in ids:
            st.session_state["verify_email_select"] = ids[0]

        with st.container(horizontal=True, vertical_alignment="bottom"):
            sel_ver_id = st.selectbox(
                "Select enquiry ID to verify in recipient INBOX",
                ids,
                key="verify_email_select",
            )
            run_imap = st.button(
                "Verify INBOX receipt via IMAP",
                type="primary",
                icon=":material/verified:",
            )

        if run_imap:
            with st.spinner("Connecting via IMAP SSL (:993) to inspect INBOX headers and body..."):
                try:
                    verify_enquiry_imap(sel_ver_id)
                    clear_cached_views()
                    st.rerun()
                except Exception as exc:
                    st.error(f"IMAP verification failed: {exc}", title="IMAP error")

        sel_case = next((c for c in check_pool if c["enquiry_id"] == sel_ver_id), None)
        ver = (sel_case or {}).get("email_verification")
        if ver:
            if ver.get("verified"):
                st.success(
                    f"Confirmed real message arrival in **{ver.get('mailbox')}** · "
                    f"IMAP UID `{ver.get('uid')}` · Message-ID `{ver.get('message_id')}`.",
                    title="Inbox receipt confirmed",
                )
                st.table(
                    {
                        "Mailbox": ver.get("mailbox", ""),
                        "Subject": ver.get("subject", ""),
                        "From": ver.get("from_addr", ""),
                        "To": ver.get("to_addr", ""),
                        "Date": ver.get("date_header", ""),
                        "Message-ID": ver.get("message_id", ""),
                    },
                    border="horizontal",
                    width="content",
                    alt="Verified IMAP email headers confirming physical delivery to the recipient inbox",
                )
                st.text_area(
                    "Delivered email body preview",
                    value=ver.get("body_preview", ""),
                    height=180,
                    disabled=True,
                    key=f"imap_body_{sel_ver_id}",
                )
            else:
                st.warning(ver.get("error", "Message not found yet."), title="Not verified")

with st.container(border=True):
    with st.container(horizontal=True, vertical_alignment="center"):
        st.subheader("n8n webhook execution logs", icon=":material/list_alt:")
        if st.button("Refresh logs", icon=":material/refresh:", type="tertiary"):
            clear_cached_views()
            st.rerun()

    intake_logs = logs.get("intake_logs") or []
    outcome_logs = logs.get("outcome_logs") or []
    col_i, col_o = st.columns(2, gap="medium")
    with col_i:
        st.markdown(f"**Webhook intake logs ({len(intake_logs)})**")
        if intake_logs:
            st.dataframe(
                list(reversed(intake_logs)),
                hide_index=True,
                alt="n8n webhook intake JSONL log entries",
            )
            st.download_button(
                "Download intake JSONL",
                data="\n".join(json.dumps(x) for x in intake_logs),
                file_name="campus_enquiries_log.jsonl",
                mime="application/jsonl",
                icon=":material/download:",
            )
        else:
            st.caption("No intake log entries written yet.")
    with col_o:
        st.markdown(f"**Decision & SMTP dispatch logs ({len(outcome_logs)})**")
        if outcome_logs:
            st.dataframe(
                list(reversed(outcome_logs)),
                hide_index=True,
                alt="n8n human-decision outcome and SMTP dispatch JSONL logs",
            )
            st.download_button(
                "Download outcome JSONL",
                data="\n".join(json.dumps(x) for x in outcome_logs),
                file_name="campus_outcomes_log.jsonl",
                mime="application/jsonl",
                icon=":material/download:",
            )
        else:
            st.caption("No outcome log entries written yet.")
