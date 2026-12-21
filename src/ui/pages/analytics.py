"""Executive Analytics Dashboard: ECharts category, outcome, latency, and governance telemetry."""

from __future__ import annotations

import streamlit as st

from src.ui.shared import (
    BACKEND_URL,
    export_cases_csv,
    extract_case_metrics,
    fetch_enquiries,
)

cases = fetch_enquiries(BACKEND_URL)
metrics = extract_case_metrics(cases)

with st.grid(4, gap="medium"):
    st.metric(
        "Approval rate :green[:material/verified:]",
        f"{metrics['approval_rate']}%" if metrics["decided"] else "—",
        f"{metrics['approved']}/{metrics['decided']} decided" if metrics["decided"] else "No decisions yet",
        border=True,
        height="stretch",
        help="Share of reviewed enquiries approved for student email dispatch.",
    )
    st.metric(
        "Avg A2A latency",
        f"{metrics['avg_latency']} ms",
        delta=f"{len(metrics['latencies'])} A2A calls",
        chart_data=metrics["spark_lat"] or None,
        chart_type="area",
        border=True,
        height="stretch",
        help="Mean JSON-RPC round-trip latency to the separate-process A2A Policy Specialist (:8001).",
    )
    st.metric(
        "Conflicts & amendments",
        str(metrics["conflicts_unresolved"] + metrics["conflicts_resolved"]),
        f"{metrics['conflicts_unresolved']} unresolved / {metrics['conflicts_resolved']} resolved",
        border=True,
        height="stretch",
        help="Total circular conflicts and temporal amendments caught by the Policy Specialist.",
    )
    st.metric(
        "IMAP inbox verified",
        str(metrics["imap_verified"]),
        f"{metrics['missing_evidence']} missing-evidence safe halts",
        border=True,
        height="stretch",
        help="Confirmed physical email deliveries in INBOX plus zero-hallucination safety escalations.",
    )

if not cases:
    st.info(
        "Analytics charts populate automatically as enquiries flow through n8n, A2A, and HITL.",
        title="Waiting for enquiry telemetry",
        icon=":material/analytics:",
    )
else:
    col1, col2 = st.columns(2, gap="medium")

    with col1:
        with st.container(border=True):
            st.subheader("Enquiries by category & routing", icon=":material/bar_chart:")
            cat_names = list(metrics["category_counts"].keys())
            verified_vals = [metrics["category_counts"][k]["verified"] for k in cat_names]
            escalated_vals = [metrics["category_counts"][k]["escalated"] for k in cat_names]
            st.echarts_chart(
                {
                    "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
                    "legend": {"top": 4},
                    "grid": {"left": "5%", "right": "4%", "bottom": "8%", "containLabel": True},
                    "xAxis": {"type": "category", "data": cat_names},
                    "yAxis": {"type": "value", "minInterval": 1},
                    "series": [
                        {"name": "Standard Verified", "type": "bar", "stack": "total", "data": verified_vals},
                        {"name": "Escalated (Conflict/Exception/Missing)", "type": "bar", "stack": "total", "data": escalated_vals},
                    ],
                },
                height=310,
                key="chart_cat_routing",
                alt="Stacked bar chart comparing standard verified versus escalated enquiries across campus categories",
            )

    with col2:
        with st.container(border=True):
            st.subheader("Workflow outcome breakdown", icon=":material/donut_large:")
            pie_items = [
                {"name": "Approved & Dispatched", "value": metrics["approved"]},
                {"name": "Awaiting Staff Review", "value": metrics["pending"]},
                {"name": "Rejected & Held", "value": metrics["rejected"]},
                {"name": "Dispatch Failed", "value": metrics["failed"]},
            ]
            pie_data = [item for item in pie_items if item["value"] > 0]
            st.echarts_chart(
                {
                    "tooltip": {"trigger": "item", "formatter": "{b}: {c} ({d}%)"},
                    "legend": {"bottom": 0},
                    "series": [
                        {
                            "name": "Workflow Status",
                            "type": "pie",
                            "radius": ["44%", "74%"],
                            "center": ["50%", "45%"],
                            "itemStyle": {"borderRadius": 6, "borderWidth": 2},
                            "label": {"formatter": "{b}: {c}"},
                            "data": pie_data,
                        }
                    ],
                },
                height=310,
                key="chart_outcomes",
                alt="Donut chart of enquiries by workflow outcome status across approved, pending, rejected, and failed states",
            )

    col3, col4 = st.columns(2, gap="medium")

    with col3:
        with st.container(border=True):
            st.subheader("A2A Policy Specialist response latency (ms)", icon=":material/speed:")
            pts = metrics["latency_points"]
            x_ids = [p["id"] for p in pts]
            y_lat = [p["latency_ms"] for p in pts]
            st.echarts_chart(
                {
                    "tooltip": {"trigger": "axis", "formatter": "Ticket #{b}<br/>A2A Latency: {c} ms"},
                    "grid": {"left": "6%", "right": "5%", "bottom": "18%", "containLabel": True},
                    "dataZoom": [{"type": "inside"}, {"type": "slider", "height": 18}],
                    "xAxis": {"type": "category", "data": x_ids, "name": "Ticket"},
                    "yAxis": {"type": "value", "name": "ms"},
                    "series": [
                        {
                            "name": "A2A Latency (ms)",
                            "type": "line",
                            "smooth": True,
                            "data": y_lat,
                            "areaStyle": {"opacity": 0.18},
                            "markLine": {
                                "data": [{"type": "average", "name": "Avg"}],
                                "label": {"formatter": "Avg: {c} ms"},
                            },
                        }
                    ],
                },
                height=310,
                key="chart_a2a_latency",
                alt="Line and area trend chart showing A2A Policy Specialist round-trip latency in milliseconds per enquiry",
            )

    with col4:
        with st.container(border=True):
            st.subheader("Governance safety & escalation triggers", icon=":material/shield:")
            gov_cats = ["Resolved Amendments", "Unresolved Conflicts", "Missing Evidence Halts", "IMAP INBOX Verified"]
            gov_vals = [
                metrics["conflicts_resolved"],
                metrics["conflicts_unresolved"],
                metrics["missing_evidence"],
                metrics["imap_verified"],
            ]
            st.echarts_chart(
                {
                    "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
                    "grid": {"left": "4%", "right": "8%", "bottom": "8%", "containLabel": True},
                    "xAxis": {"type": "value", "minInterval": 1},
                    "yAxis": {"type": "category", "data": gov_cats},
                    "series": [
                        {
                            "type": "bar",
                            "data": gov_vals,
                            "label": {"show": True, "position": "right"},
                        }
                    ],
                },
                height=310,
                key="chart_governance",
                alt="Horizontal bar chart summarizing resolved circular amendments, unresolved conflicts, missing evidence escalations, and IMAP verified emails",
            )

    with st.container(border=True):
        with st.container(horizontal=True, vertical_alignment="center"):
            with st.container(gap=None):
                st.markdown("**Project Evaluation Export**")
                st.caption("Download the complete multi-agent enquiry, citation, A2A latency, and IMAP dataset for final review.")
            st.download_button(
                "Download full telemetry CSV",
                data=export_cases_csv(cases),
                file_name="northbridge_mas_analytics.csv",
                mime="text/csv",
                type="primary",
                icon=":material/download:",
            )
