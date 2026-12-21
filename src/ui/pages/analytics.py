"""Executive Analytics Dashboard: concentric rings, circular orbit, sunburst, radar, and trends."""

from __future__ import annotations

import streamlit as st

from src.ui.shared import (
    BACKEND_URL,
    export_cases_csv,
    extract_case_metrics,
    fetch_enquiries,
    fetch_health,
)
from src.ui.visuals import (
    build_circular_topology_echarts,
    build_multi_ring_gauge_echarts,
    build_policy_sunburst_echarts,
    build_radar_health_echarts,
)

health = fetch_health(BACKEND_URL)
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

# Row 1: Concentric Gauges + Circular Orbital Network
row1_c1, row1_c2 = st.columns(2, gap="medium")
with row1_c1:
    with st.container(border=True, key="analytics_rings"):
        st.subheader("Concentric KPI & SLA ring gauges", icon=":material/donut_large:")
        st.echarts_chart(
            build_multi_ring_gauge_echarts(metrics),
            height=315,
            key="analytics_chart_rings",
            alt="Concentric three-ring gauge chart showing HITL approval percentage, IMAP verified mail percentage, and safety guard rate",
        )

with row1_c2:
    with st.container(border=True, key="analytics_orbit"):
        st.subheader("Circular agent & tool orbit network", icon=":material/hub:")
        st.echarts_chart(
            build_circular_topology_echarts(health, metrics),
            height=315,
            key="analytics_chart_orbit",
            alt="Interactive circular graph connecting Student Portal, n8n Intake, CrewAI Enquiry, Hybrid RAG, A2A Specialist, LangGraph HITL, and Gmail IMAP",
        )

if not cases:
    st.info(
        "Detailed category trends and latency series populate once enquiries are processed.",
        title="Waiting for enquiry telemetry",
        icon=":material/analytics:",
    )
else:
    row2_c1, row2_c2 = st.columns(2, gap="medium")
    with row2_c1:
        with st.container(border=True):
            st.subheader("Enquiries by category & escalation split", icon=":material/bar_chart:")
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

    with row2_c2:
        with st.container(border=True, key="analytics_radar"):
            st.subheader("Multi-layer MAS governance radar", icon=":material/radar:")
            st.echarts_chart(
                build_radar_health_echarts(metrics),
                height=310,
                key="analytics_chart_radar",
                alt="Circular radar chart evaluating RAG grounding, conflict safety, A2A speed, n8n automation, and IMAP verification",
            )

    row3_c1, row3_c2 = st.columns(2, gap="medium")
    with row3_c1:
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
                            "areaStyle": {"opacity": 0.22},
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

    with row3_c2:
        with st.container(border=True, key="analytics_sunburst"):
            st.subheader("Policy corpus & conflict sunburst layers", icon=":material/workspaces:")
            st.echarts_chart(
                build_policy_sunburst_echarts(),
                height=310,
                key="analytics_chart_sunburst",
                alt="Interactive multi-ring sunburst showing issuing campus offices and linked policy handbooks and circulars",
            )

    with st.container(border=True):
        with st.container(horizontal=True, vertical_alignment="center"):
            with st.container(gap=None):
                st.markdown("**Project Evaluation Export**")
                st.caption(
                    "Download the complete multi-agent enquiry, citation, A2A latency, and IMAP dataset for final review."
                )
            st.download_button(
                "Download full telemetry CSV",
                data=export_cases_csv(cases),
                file_name="northbridge_mas_analytics.csv",
                mime="text/csv",
                type="primary",
                icon=":material/download:",
            )
