"""Enquiry Hub: layered orbital visuals, preset scenario cards, and live AI chat assistant."""

from __future__ import annotations

import json
import uuid

import streamlit as st

from src.ui.shared import (
    BACKEND_URL,
    DEFAULT_TEST_EMAIL,
    PRESET_ENQUIRIES,
    case_progress_fraction,
    clear_cached_views,
    export_case_markdown,
    extract_case_metrics,
    fetch_enquiries,
    fetch_health,
    render_architecture_dialog,
    render_status_label,
    submit_enquiry_request,
)
from src.ui.visuals import (
    build_circular_topology_echarts,
    build_multi_ring_gauge_echarts,
    render_stage_stepper_circles,
)

health = fetch_health(BACKEND_URL)
cases = fetch_enquiries(BACKEND_URL)
metrics = extract_case_metrics(cases)
n8n_up = bool(health.get("n8n_healthy"))

with st.container(border=True, key="intake_shell"):
    with st.container(horizontal=True, vertical_alignment="center"):
        with st.container(gap=None):
            st.markdown("### Student Enquiry Portal & Live Multi-Agent Orbit")
            st.caption(
                "Pick a glowing scenario preset chip or switch to live conversational AI chat. "
                "Every query runs across CrewAI, Hybrid RAG, A2A (:8001), LangGraph HITL & n8n."
            )
        with st.container(horizontal=True, horizontal_alignment="right", width="content"):
            show_orbit = st.toggle("Show orbital visuals", value=True, key="toggle_hub_orbit")
            if st.button("Diagram", icon=":material/account_tree:", type="tertiary"):
                render_architecture_dialog()

    if show_orbit:
        g_col1, g_col2 = st.columns([1.25, 1.0], gap="medium")
        with g_col1:
            with st.container(border=True):
                st.markdown("**:blue[:material/hub:] Circular Multi-Agent Topology**")
                st.echarts_chart(
                    build_circular_topology_echarts(health, metrics),
                    height=265,
                    key="hub_orbit_graph",
                    alt="Circular orbital graph connecting Student Portal, n8n Intake, CrewAI Enquiry, Hybrid RAG, A2A Specialist, LangGraph HITL, and Gmail IMAP",
                )
        with g_col2:
            with st.container(border=True):
                st.markdown("**:orange[:material/donut_large:] Concentric Health Rings**")
                st.echarts_chart(
                    build_multi_ring_gauge_echarts(metrics),
                    height=265,
                    key="hub_ring_gauges",
                    alt="Concentric three-ring gauge chart showing HITL approval percentage, IMAP verified percentage, and safety guard percentage",
                )

    intake_mode = st.segmented_control(
        "Choose intake experience",
        [":material/assignment: Guided enquiry portal", ":material/chat: Live conversational assistant"],
        default=":material/assignment: Guided enquiry portal",
        key="enquiry_intake_mode",
        label_visibility="collapsed",
    )

if intake_mode == ":material/assignment: Guided enquiry portal":
    with st.container(border=True, key="kpi_wall"):
        st.markdown("**Quick scenario presets** · :orange-badge[1-click load]")
        preset_labels = ["Custom enquiry"] + list(PRESET_ENQUIRIES.keys())
        preset_choice = st.pills(
            "Select a sample campus scenario",
            preset_labels,
            default=st.session_state.get("preset_choice", "Custom enquiry"),
            key="preset_pill_choice",
            label_visibility="collapsed",
        )
        selected_preset = preset_choice or "Custom enquiry"
        st.session_state["preset_choice"] = selected_preset

        preset_meta = PRESET_ENQUIRIES.get(selected_preset, {})
        default_student = preset_meta.get("student", "Aarav Sharma")
        default_query = preset_meta.get("query", "")
        if preset_meta:
            st.caption(
                f"Loaded **{preset_meta.get('category')}** scenario · "
                f":blue-badge[{preset_meta.get('tag')}]"
            )

        with st.form("enquiry_form", border=False):
            col_a, col_b = st.columns(2)
            student_name = col_a.text_input(
                "Student full name",
                value=default_student,
                placeholder="e.g., Aarav Sharma",
            )
            student_email = col_b.text_input(
                "Recipient email address",
                value=DEFAULT_TEST_EMAIL,
                help="Staff-approved responses will be sent here through n8n SMTP.",
                placeholder="student@example.com",
            )
            query_text = st.text_area(
                "Campus rule question or petition",
                value=default_query,
                height=115,
                placeholder=(
                    "Ask about attendance condonation, supplementary exams, fee installments, "
                    "scholarships, library fines, or test an out-of-scope topic..."
                ),
            )
            with st.container(horizontal=True, vertical_alignment="bottom"):
                dispatch_mode = st.segmented_control(
                    "Intake pipeline channel",
                    ["Trigger via n8n webhook", "Direct backend API"],
                    default="Trigger via n8n webhook" if n8n_up else "Direct backend API",
                )
                submitted = st.form_submit_button(
                    "Run multi-agent workflow",
                    type="primary",
                    icon=":material/send:",
                    width="content",
                )

        if submitted:
            if not query_text.strip() or not student_email.strip():
                st.warning("Please enter both a recipient email and a student question.", title="Missing fields")
            else:
                via_n8n = dispatch_mode == "Trigger via n8n webhook"
                with st.status("Executing multi-agent campus helpdesk pipeline...", expanded=True) as run_status:
                    st.write("1. Submitting enquiry to FastAPI / n8n webhook intake...")
                    try:
                        state_obj = submit_enquiry_request(
                            {
                                "student_name": student_name.strip(),
                                "student_email": student_email.strip(),
                                "query": query_text.strip(),
                                "source_channel": "streamlit_ui",
                            },
                            via_n8n=via_n8n,
                        )
                        st.write("2. Retrieved Hybrid RAG passages & consulted A2A Policy Specialist (:8001)...")
                        st.write("3. Completed Response Reviewer audit & LangGraph conditional routing.")
                        run_status.update(
                            label=f"Completed {state_obj.get('enquiry_id', '')} ({state_obj.get('route_category', '')})",
                            state="complete",
                            expanded=False,
                        )
                        st.session_state["last_submission"] = state_obj
                        if isinstance(state_obj, dict) and state_obj.get("enquiry_id"):
                            st.session_state["selected_enquiry_id"] = state_obj["enquiry_id"]
                        clear_cached_views()
                        st.toast("Enquiry processed! Ready for staff review.", icon=":material/check_circle:")
                    except Exception as exc:
                        run_status.update(label="Multi-agent workflow failed", state="error")
                        st.error(f"Workflow execution failed: {exc}", title="Execution error")

    last_sub = st.session_state.get("last_submission")
    if isinstance(last_sub, dict) and last_sub.get("enquiry_id"):
        with st.container(border=True, key="result_shell"):
            frac, stage_label = case_progress_fraction(last_sub)
            with st.container(horizontal=True, vertical_alignment="center"):
                with st.container(gap=None):
                    st.subheader(f"Latest result: `{last_sub['enquiry_id']}`", icon=":material/task_alt:")
                    st.markdown(
                        f"{render_status_label(last_sub.get('workflow_status', ''))} &nbsp; "
                        f"Category: `{last_sub.get('category', '')}` · "
                        f"Route: `{last_sub.get('route_category', '')}` · "
                        f"A2A Latency: `{(last_sub.get('a2a_exchange') or {}).get('latency_ms', 0)} ms`"
                    )
                with st.container(horizontal=True, horizontal_alignment="right", width="content"):
                    if st.button("Open in HITL review", type="primary", icon=":material/fact_check:"):
                        st.session_state["selected_enquiry_id"] = last_sub["enquiry_id"]
                        st.switch_page("pages/hitl_review.py")

            render_stage_stepper_circles(last_sub)
            st.progress(frac, text=stage_label)
            if last_sub.get("escalation_reasons"):
                st.warning(
                    "\n".join(f"- {r}" for r in last_sub["escalation_reasons"]),
                    title="Human staff approval required",
                )

            st.text_area(
                "Reviewed draft policy response",
                value=last_sub.get("draft_response", ""),
                height=175,
                disabled=True,
                key="last_draft_preview",
            )

            cits = last_sub.get("citations") or []
            if cits:
                cit_rows = [
                    {
                        "Document": c.get("source"),
                        "Page": c.get("page"),
                        "Section": c.get("section"),
                        "Excerpt": c.get("quote", "")[:140],
                    }
                    for c in cits
                ]
                st.dataframe(
                    cit_rows,
                    hide_index=True,
                    alt="Verified RAG citations supporting the latest draft response",
                )

            with st.container(horizontal=True):
                st.download_button(
                    "Download JSON evidence",
                    data=json.dumps(last_sub, indent=2, ensure_ascii=False),
                    file_name=f"{last_sub['enquiry_id']}.json",
                    mime="application/json",
                    icon=":material/data_object:",
                )
                st.download_button(
                    "Download Markdown brief",
                    data=export_case_markdown(last_sub),
                    file_name=f"{last_sub['enquiry_id']}.md",
                    mime="text/markdown",
                    icon=":material/description:",
                )

else:
    with st.container(border=True, key="chat_shell"):
        with st.container(horizontal=True, vertical_alignment="center"):
            with st.container(gap=None):
                st.subheader("Interactive Campus Policy Assistant", icon=":material/smart_toy:")
                st.caption(
                    "Ask questions conversationally — each reply runs CrewAI + A2A + RAG and queues an auditable ticket."
                )
            chat_email = st.text_input(
                "Student email for chat tickets",
                value=DEFAULT_TEST_EMAIL,
                key="chat_student_email",
                width=280,
            )
            if st.button("Clear chat", icon=":material/delete_sweep:", type="tertiary"):
                st.session_state["chat_messages"] = []
                st.rerun()

    history: list[dict] = st.session_state.setdefault("chat_messages", [])
    for msg in history:
        with st.chat_message(msg["role"], avatar=":material/person:" if msg["role"] == "user" else ":material/school:"):
            if steps := msg.get("steps"):
                with st.status(f"Multi-agent execution ({msg.get('latency_ms', 0)} ms A2A)", type="compact", state="complete"):
                    for step in steps:
                        with st.status(step["label"], type="step", state="complete"):
                            st.markdown(step["detail"])
            st.markdown(msg["content"])
            if msg.get("enquiry_id"):
                st.caption(
                    f"Ticket `{msg['enquiry_id']}` · Route `{msg.get('route', '')}` · Citations `{msg.get('citations_count', 0)}`"
                )
                st.feedback("thumbs", key=f"chat_fb_{msg['id']}", persist_state="session")

    suggested_prompt = None
    if not history:
        picked = st.pills(
            "Suggested student questions",
            [f"{v['icon']} {k}" for k, v in list(PRESET_ENQUIRIES.items())[:4]],
            key="chat_suggestion_pills",
        )
        if picked:
            for key_name, meta in PRESET_ENQUIRIES.items():
                if key_name in picked:
                    suggested_prompt = meta["query"]
                    break

    typed_prompt = st.chat_input(
        "Ask about Northbridge attendance, exam rules, fees, library borrowing, or scholarships...",
        submit_mode="disable",
    )
    prompt = typed_prompt or suggested_prompt

    if prompt:
        history.append({"id": uuid.uuid4().hex, "role": "user", "content": prompt})
        with st.chat_message("user", avatar=":material/person:"):
            st.markdown(prompt)

        with st.chat_message("assistant", avatar=":material/school:"):
            steps_log: list[dict[str, str]] = []
            with st.status(":shimmer[Orchestrating Enquiry, A2A Specialist & Reviewer agents...]", type="compact") as think:
                try:
                    with st.status("Enquiry Agent & Hybrid RAG Retrieval", type="step") as s1:
                        st.write("Classifying topic & querying handbook + 2026 circulars via Dense + BM25 RRF.")
                        res = submit_enquiry_request(
                            {
                                "student_name": "Campus Student",
                                "student_email": chat_email.strip() or DEFAULT_TEST_EMAIL,
                                "query": prompt,
                                "source_channel": "streamlit_chat",
                            },
                            via_n8n=n8n_up,
                        )
                        cits = res.get("citations") or []
                        s1_detail = f"Category `{res.get('category')}` · Found `{len(cits)}` authoritative citations."
                        st.markdown(s1_detail)
                        s1.update(state="complete")
                        steps_log.append({"label": "Enquiry Agent & Hybrid RAG Retrieval", "detail": s1_detail})

                    a2a = res.get("a2a_exchange") or {}
                    with st.status("Separate-Process A2A Policy Specialist (:8001)", type="step") as s2:
                        confs = res.get("conflicts_detected") or []
                        s2_detail = (
                            f"A2A Task `{a2a.get('task_id', '')}` returned `{len(confs)}` conflict/amendment flags "
                            f"in `{a2a.get('latency_ms', 0)} ms`."
                        )
                        st.markdown(s2_detail)
                        s2.update(state="complete")
                        steps_log.append({"label": "Separate-Process A2A Policy Specialist (:8001)", "detail": s2_detail})

                    with st.status("Response Reviewer & LangGraph Gate", type="step") as s3:
                        s3_detail = f"Routed to `{res.get('route_category')}` -> `{res.get('workflow_status')}`."
                        st.markdown(s3_detail)
                        s3.update(state="complete")
                        steps_log.append({"label": "Response Reviewer & LangGraph Gate", "detail": s3_detail})

                    think.update(
                        label=f"Completed via A2A ({a2a.get('latency_ms', 0)} ms) · Queued `{res.get('enquiry_id')}`",
                        state="complete",
                    )

                    reply_text = res.get("draft_response") or "Enquiry recorded and escalated to campus staff."
                    st.markdown(reply_text)
                    st.session_state["last_submission"] = res
                    st.session_state["selected_enquiry_id"] = res.get("enquiry_id")
                    clear_cached_views()

                    history.append(
                        {
                            "id": uuid.uuid4().hex,
                            "role": "assistant",
                            "content": reply_text,
                            "enquiry_id": res.get("enquiry_id"),
                            "route": res.get("route_category"),
                            "citations_count": len(cits),
                            "latency_ms": a2a.get("latency_ms", 0),
                            "steps": steps_log,
                        }
                    )
                    st.rerun()
                except Exception as exc:
                    think.update(label="Agent execution error", state="error")
                    st.error(f"Assistant request failed: {exc}", title="Execution error")
