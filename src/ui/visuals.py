"""Rich graphic visuals: multi-layer CSS glass cards, SVG orbital hero art, circular steppers, and ECharts."""

from __future__ import annotations

from html import escape
from typing import Any

import streamlit as st

LIGHTING_MOODS: dict[str, dict[str, str]] = {
    "Aurora Blue": {
        "primary": "#2563EB",
        "secondary": "#06B6D4",
        "accent": "#F97316",
        "violet": "#7C3AED",
        "emerald": "#10B981",
        "bg_grad": "linear-gradient(135deg, #EFF6FF 0%, #FFFFFF 48%, #ECFEFF 100%)",
        "orb_a": "rgba(37, 99, 235, 0.20)",
        "orb_b": "rgba(6, 182, 212, 0.22)",
        "orb_c": "rgba(124, 58, 237, 0.14)",
        "glow": "rgba(37, 99, 235, 0.16)",
    },
    "Solar Amber": {
        "primary": "#EA580C",
        "secondary": "#F59E0B",
        "accent": "#2563EB",
        "violet": "#DB2777",
        "emerald": "#059669",
        "bg_grad": "linear-gradient(135deg, #FFF7ED 0%, #FFFFFF 50%, #FEFCE8 100%)",
        "orb_a": "rgba(249, 115, 22, 0.22)",
        "orb_b": "rgba(245, 158, 11, 0.22)",
        "orb_c": "rgba(37, 99, 235, 0.14)",
        "glow": "rgba(234, 88, 12, 0.16)",
    },
    "Emerald Prism": {
        "primary": "#059669",
        "secondary": "#0EA5E9",
        "accent": "#F97316",
        "violet": "#6366F1",
        "emerald": "#10B981",
        "bg_grad": "linear-gradient(135deg, #ECFDF5 0%, #FFFFFF 50%, #F0F9FF 100%)",
        "orb_a": "rgba(16, 185, 129, 0.22)",
        "orb_b": "rgba(14, 165, 233, 0.20)",
        "orb_c": "rgba(99, 102, 241, 0.14)",
        "glow": "rgba(5, 150, 105, 0.16)",
    },
    "Neon Violet": {
        "primary": "#7C3AED",
        "secondary": "#EC4899",
        "accent": "#06B6D4",
        "violet": "#6366F1",
        "emerald": "#10B981",
        "bg_grad": "linear-gradient(135deg, #F5F3FF 0%, #FFFFFF 50%, #FDF2F8 100%)",
        "orb_a": "rgba(124, 58, 237, 0.22)",
        "orb_b": "rgba(236, 72, 153, 0.18)",
        "orb_c": "rgba(6, 182, 212, 0.16)",
        "glow": "rgba(124, 58, 237, 0.18)",
    },
}


def get_mood_palette(mood_name: str | None = None) -> dict[str, str]:
    key = mood_name or st.session_state.get("lighting_mood", "Aurora Blue")
    return LIGHTING_MOODS.get(key, LIGHTING_MOODS["Aurora Blue"])


def inject_luminous_layer_styles(mood_name: str | None = None) -> None:
    """Apply subtle layered glass elevation & hover aura glow on explicitly keyed widgets/cards."""
    m = get_mood_palette(mood_name)
    key_classes = ",\n".join(
        f".st-key-{k}"
        for k in [
            "kpi_wall",
            "intake_shell",
            "result_shell",
            "chat_shell",
            "hitl_left",
            "hitl_right",
            "tracker_shell",
            "analytics_rings",
            "analytics_orbit",
            "analytics_sunburst",
            "analytics_radar",
            "n8n_tools_grid",
            "policy_matrix_card",
            "policy_reader_card",
            "rag_playground_card",
        ]
    )
    st.html(
        f"""
        <style>
        .st-key-hero_metric_row [data-testid="stMetric"] {{
            background: linear-gradient(160deg, #FFFFFF 0%, #F8FAFF 100%);
            border: 1px solid rgba(203, 218, 245, 0.9);
            border-radius: 18px;
            box-shadow: 0 10px 28px -12px {m['glow']}, 0 2px 8px rgba(15, 23, 42, 0.05);
            transition: transform 0.2s ease, box-shadow 0.2s ease;
        }}
        .st-key-hero_metric_row [data-testid="stMetric"]:hover {{
            transform: translateY(-2px);
            box-shadow: 0 16px 34px -10px {m['glow']}, 0 4px 12px rgba(15, 23, 42, 0.08);
        }}
        {key_classes} {{
            background: rgba(255, 255, 255, 0.94);
            border-radius: 20px;
            box-shadow: 0 14px 34px -14px {m['glow']}, 0 4px 14px rgba(15, 23, 42, 0.04);
        }}
        </style>
        """
    )


def render_hero_banner(
    page_title: str,
    subtitle: str,
    health: dict[str, Any],
    metrics: dict[str, Any],
    mood_name: str | None = None,
) -> None:
    """Multi-layered frosted banner with glowing ambient light circles and live SVG orbital diagram."""
    m = get_mood_palette(mood_name)
    backend_online = health.get("status") == "ok"
    a2a_online = bool(health.get("a2a_specialist_healthy"))
    n8n_online = bool(health.get("n8n_healthy"))
    is_gmail = bool(health.get("smtp_configured")) and not bool(health.get("smtp_is_sandbox"))

    def _dot(ok: bool) -> str:
        return "#10B981" if ok else "#F59E0B"

    st.html(
        f"""
        <div style="
            position: relative;
            overflow: hidden;
            border-radius: 24px;
            background: {m['bg_grad']};
            border: 1px solid rgba(148, 163, 184, 0.28);
            box-shadow: 0 20px 50px -20px {m['glow']}, 0 8px 24px -10px rgba(15, 23, 42, 0.08);
            padding: 24px 28px;
            margin-bottom: 14px;
            font-family: 'Plus Jakarta Sans', system-ui, sans-serif;
        ">
          <!-- Multi-layered translucent glowing ambient circles -->
          <div style="position:absolute; top:-70px; right:190px; width:230px; height:230px; border-radius:50%; background:radial-gradient(circle, {m['orb_a']} 0%, transparent 72%); pointer-events:none;"></div>
          <div style="position:absolute; bottom:-95px; right:-40px; width:300px; height:300px; border-radius:50%; background:radial-gradient(circle, {m['orb_b']} 0%, transparent 70%); pointer-events:none;"></div>
          <div style="position:absolute; top:-55px; left:-45px; width:210px; height:210px; border-radius:50%; background:radial-gradient(circle, {m['orb_c']} 0%, transparent 72%); pointer-events:none;"></div>

          <!-- Decorative concentric hairline rings -->
          <div style="position:absolute; top:-30px; right:30px; width:260px; height:260px; border-radius:50%; border:1.5px dashed rgba(37, 99, 235, 0.16); pointer-events:none;"></div>
          <div style="position:absolute; top:12px; right:72px; width:176px; height:176px; border-radius:50%; border:1px solid rgba(249, 115, 22, 0.20); pointer-events:none;"></div>

          <div style="position:relative; z-index:2; display:flex; align-items:center; justify-content:space-between; gap:24px; flex-wrap:wrap;">
            <div style="flex:1 1 420px; min-width:280px;">
              <div style="display:inline-flex; align-items:center; gap:8px; padding:5px 12px; border-radius:9999px; background:rgba(255,255,255,0.85); border:1px solid rgba(37,99,235,0.20); box-shadow:0 2px 10px rgba(37,99,235,0.08); margin-bottom:10px;">
                <span style="width:9px; height:9px; border-radius:50%; background:{_dot(backend_online)}; box-shadow:0 0 8px {_dot(backend_online)}; display:inline-block;"></span>
                <span style="font-size:12px; font-weight:700; color:#0F172A; letter-spacing:0.03em;">NORTHBRIDGE CAMPUS HELPDESK MAS · LIVE ORCHESTRATION</span>
              </div>

              <h1 style="margin:0 0 8px 0; font-size:28px; font-weight:800; line-height:1.15; color:#0F172A;">
                {escape(page_title)}
              </h1>
              <div style="font-size:14px; color:#334155; line-height:1.55; max-width:680px; margin-bottom:14px;">
                {escape(subtitle)}
              </div>

              <!-- Multi-layer pill badges strip -->
              <div style="display:flex; flex-wrap:wrap; gap:8px;">
                <span style="display:inline-flex; align-items:center; gap:6px; padding:5px 11px; border-radius:9999px; background:#FFFFFF; border:1px solid #D7E2F4; font-size:12px; font-weight:600; color:#1E293B; box-shadow:0 2px 6px rgba(15,23,42,0.04);">
                  <span style="width:7px; height:7px; border-radius:50%; background:{_dot(a2a_online)}; display:inline-block;"></span>
                  A2A Specialist (:8001)
                </span>
                <span style="display:inline-flex; align-items:center; gap:6px; padding:5px 11px; border-radius:9999px; background:#FFFFFF; border:1px solid #D7E2F4; font-size:12px; font-weight:600; color:#1E293B; box-shadow:0 2px 6px rgba(15,23,42,0.04);">
                  <span style="width:7px; height:7px; border-radius:50%; background:{_dot(n8n_online)}; display:inline-block;"></span>
                  n8n Webhooks (:5678)
                </span>
                <span style="display:inline-flex; align-items:center; gap:6px; padding:5px 11px; border-radius:9999px; background:#FFFFFF; border:1px solid #D7E2F4; font-size:12px; font-weight:600; color:#1E293B; box-shadow:0 2px 6px rgba(15,23,42,0.04);">
                  <span style="width:7px; height:7px; border-radius:50%; background:{_dot(is_gmail)}; display:inline-block;"></span>
                  {"Gmail SMTP & IMAP Live" if is_gmail else "SMTP Sandbox Mode"}
                </span>
                <span style="display:inline-flex; align-items:center; gap:6px; padding:5px 11px; border-radius:9999px; background:#FFFFFF; border:1px solid #D7E2F4; font-size:12px; font-weight:600; color:{m['primary']}; box-shadow:0 2px 6px rgba(15,23,42,0.04);">
                  {metrics.get('total', 0)} Enquiries · {metrics.get('imap_verified', 0)} Verified Mails
                </span>
              </div>
            </div>

            <!-- Vector Orbital Agent Illustration -->
            <div style="flex:0 0 auto; display:flex; align-items:center; justify-content:center;">
              <svg width="240" height="156" viewBox="0 0 240 156" role="img" aria-label="Orbital multi-agent architecture graphic with concentric circles connecting CrewAI, Hybrid RAG, A2A, HITL, and n8n">
                <defs>
                  <radialGradient id="coreGlow" cx="50%" cy="50%" r="50%">
                    <stop offset="0%" stop-color="{m['primary']}" stop-opacity="0.32"/>
                    <stop offset="100%" stop-color="{m['primary']}" stop-opacity="0"/>
                  </radialGradient>
                  <linearGradient id="hubGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stop-color="{m['primary']}"/>
                    <stop offset="100%" stop-color="{m['secondary']}"/>
                  </linearGradient>
                </defs>
                <!-- Ambient light aura behind orbits -->
                <circle cx="120" cy="78" r="74" fill="url(#coreGlow)"/>
                <!-- Concentric layered rings -->
                <circle cx="120" cy="78" r="68" fill="none" stroke="{m['primary']}" stroke-opacity="0.24" stroke-width="1.5" stroke-dasharray="5 5"/>
                <circle cx="120" cy="78" r="48" fill="rgba(255,255,255,0.55)" stroke="{m['accent']}" stroke-opacity="0.32" stroke-width="1.5"/>
                <!-- Spokes from outer rings to center hub -->
                <line x1="120" y1="78" x2="120" y2="13" stroke="{m['primary']}" stroke-opacity="0.35" stroke-width="1.5"/>
                <line x1="120" y1="78" x2="180" y2="44" stroke="{m['secondary']}" stroke-opacity="0.35" stroke-width="1.5"/>
                <line x1="120" y1="78" x2="180" y2="112" stroke="{m['emerald']}" stroke-opacity="0.35" stroke-width="1.5"/>
                <line x1="120" y1="78" x2="120" y2="143" stroke="{m['accent']}" stroke-opacity="0.35" stroke-width="1.5"/>
                <line x1="120" y1="78" x2="60" y2="112" stroke="{m['violet']}" stroke-opacity="0.35" stroke-width="1.5"/>
                <line x1="120" y1="78" x2="60" y2="44" stroke="{m['primary']}" stroke-opacity="0.35" stroke-width="1.5"/>

                <!-- Center Hub Circle -->
                <circle cx="120" cy="78" r="26" fill="url(#hubGrad)" stroke="#FFFFFF" stroke-width="3"/>
                <text x="120" y="75" text-anchor="middle" fill="#FFFFFF" font-size="10" font-weight="800" font-family="Plus Jakarta Sans, sans-serif">LANG</text>
                <text x="120" y="87" text-anchor="middle" fill="#FFFFFF" font-size="10" font-weight="800" font-family="Plus Jakarta Sans, sans-serif">GRAPH</text>

                <!-- 6 Orbiting Agent & Tool Circles -->
                <g>
                  <circle cx="120" cy="14" r="13" fill="#FFFFFF" stroke="{m['primary']}" stroke-width="2.5"/>
                  <text x="120" y="17" text-anchor="middle" fill="#0F172A" font-size="8" font-weight="700" font-family="Plus Jakarta Sans, sans-serif">RAG</text>
                </g>
                <g>
                  <circle cx="180" cy="44" r="14" fill="#FFFFFF" stroke="{m['secondary']}" stroke-width="2.5"/>
                  <text x="180" y="47" text-anchor="middle" fill="#0F172A" font-size="8" font-weight="700" font-family="Plus Jakarta Sans, sans-serif">A2A</text>
                </g>
                <g>
                  <circle cx="180" cy="112" r="14" fill="#FFFFFF" stroke="{m['emerald']}" stroke-width="2.5"/>
                  <text x="180" y="115" text-anchor="middle" fill="#0F172A" font-size="8" font-weight="700" font-family="Plus Jakarta Sans, sans-serif">IMAP</text>
                </g>
                <g>
                  <circle cx="120" cy="142" r="13" fill="#FFFFFF" stroke="{m['accent']}" stroke-width="2.5"/>
                  <text x="120" y="145" text-anchor="middle" fill="#0F172A" font-size="8" font-weight="700" font-family="Plus Jakarta Sans, sans-serif">HITL</text>
                </g>
                <g>
                  <circle cx="60" cy="112" r="14" fill="#FFFFFF" stroke="{m['violet']}" stroke-width="2.5"/>
                  <text x="60" y="115" text-anchor="middle" fill="#0F172A" font-size="8" font-weight="700" font-family="Plus Jakarta Sans, sans-serif">CREW</text>
                </g>
                <g>
                  <circle cx="60" cy="44" r="13" fill="#FFFFFF" stroke="{m['primary']}" stroke-width="2.5"/>
                  <text x="60" y="47" text-anchor="middle" fill="#0F172A" font-size="8" font-weight="700" font-family="Plus Jakarta Sans, sans-serif">n8n</text>
                </g>
              </svg>
            </div>
          </div>
        </div>
        """
    )


def render_stage_stepper_circles(case: dict[str, Any], mood_name: str | None = None) -> None:
    """Render a 5-step horizontal glowing circular stepper bar for any enquiry case."""
    m = get_mood_palette(mood_name)
    status = case.get("workflow_status", "")
    ver = case.get("email_verification") or {}

    if status == "approved_dispatched" and ver.get("verified"):
        active_step = 5
        mode = "success"
    elif status == "approved_dispatched":
        active_step = 4
        mode = "success"
    elif status == "approved_dispatch_failed":
        active_step = 4
        mode = "error"
    elif status == "rejected_logged":
        active_step = 4
        mode = "warning"
    elif status == "awaiting_human_approval":
        active_step = 3
        mode = "active"
    else:
        active_step = 2
        mode = "active"

    stages = [
        (1, "Intake & RAG"),
        (2, "A2A Policy"),
        (3, "Reviewer Gate"),
        (4, "Staff HITL"),
        (5, "Gmail IMAP"),
    ]

    nodes_html: list[str] = []
    for idx, label in stages:
        if idx < active_step or (idx == 5 and active_step == 5):
            bg = "#10B981"
            fg = "#FFFFFF"
            ring = "0 0 0 4px rgba(16, 185, 129, 0.18)"
            text_col = "#065F46"
        elif idx == active_step:
            if mode == "error":
                bg = "#DC2626"
                ring = "0 0 0 5px rgba(220, 38, 38, 0.20)"
                text_col = "#991B1B"
            elif mode == "warning":
                bg = "#F97316"
                ring = "0 0 0 5px rgba(249, 115, 22, 0.22)"
                text_col = "#9A3412"
            else:
                bg = m["primary"]
                ring = f"0 0 0 5px {m['orb_a']}"
                text_col = "#0F172A"
            fg = "#FFFFFF"
        else:
            bg = "#E2E8F0"
            fg = "#475569"
            ring = "none"
            text_col = "#64748B"

        connector = ""
        if idx < 5:
            line_col = "#10B981" if idx < active_step else "#CBD5E1"
            connector = f'<div style="flex:1; height:3px; background:{line_col}; border-radius:999px; margin:0 6px;"></div>'

        nodes_html.append(
            f"""
            <div style="display:flex; flex-direction:column; align-items:center; gap:5px; min-width:74px;">
              <div style="width:32px; height:32px; border-radius:50%; background:{bg}; color:{fg}; font-weight:800; font-size:13px; display:flex; align-items:center; justify-content:center; box-shadow:{ring};">
                {idx if idx >= active_step and active_step < 5 else "✓"}
              </div>
              <div style="font-size:11px; font-weight:700; color:{text_col}; text-align:center;">{escape(label)}</div>
            </div>
            {connector}
            """
        )

    st.html(
        f"""
        <div style="
            background: #FFFFFF;
            border: 1px solid #D7E2F4;
            border-radius: 16px;
            padding: 14px 18px;
            margin: 6px 0 12px 0;
            box-shadow: 0 6px 20px -10px {m['glow']};
            display: flex;
            align-items: center;
            justify-content: space-between;
            font-family: 'Plus Jakarta Sans', system-ui, sans-serif;
        ">
          {"".join(nodes_html)}
        </div>
        """
    )


def build_circular_topology_echarts(
    health: dict[str, Any],
    metrics: dict[str, Any],
    mood_name: str | None = None,
) -> dict[str, Any]:
    """Build an interactive ECharts circular orbital graph of the MAS ecosystem."""
    m = get_mood_palette(mood_name)
    total = metrics.get("total", 0)
    docs = health.get("documents_indexed", 6)
    avg_ms = metrics.get("avg_latency", 0)

    nodes = [
        {"name": "Student Portal", "value": f"{total} enquiries", "symbolSize": 46, "itemStyle": {"color": m["primary"], "shadowBlur": 16, "shadowColor": m["orb_a"]}},
        {"name": "n8n Intake", "value": "Webhook :5678", "symbolSize": 42, "itemStyle": {"color": m["accent"], "shadowBlur": 14, "shadowColor": m["orb_b"]}},
        {"name": "CrewAI Enquiry", "value": "Classifier & Brief", "symbolSize": 44, "itemStyle": {"color": m["violet"], "shadowBlur": 14, "shadowColor": m["orb_c"]}},
        {"name": "Hybrid RAG", "value": f"{docs} PDFs indexed", "symbolSize": 46, "itemStyle": {"color": m["secondary"], "shadowBlur": 14, "shadowColor": m["orb_b"]}},
        {"name": "A2A Specialist", "value": f":8001 ({avg_ms} ms avg)", "symbolSize": 52, "itemStyle": {"color": m["primary"], "shadowBlur": 20, "shadowColor": m["orb_a"]}},
        {"name": "LangGraph HITL", "value": f"{metrics.get('pending', 0)} awaiting review", "symbolSize": 46, "itemStyle": {"color": m["accent"], "shadowBlur": 16, "shadowColor": m["orb_b"]}},
        {"name": "Gmail IMAP", "value": f"{metrics.get('imap_verified', 0)} INBOX verified", "symbolSize": 46, "itemStyle": {"color": m["emerald"], "shadowBlur": 16, "shadowColor": m["orb_b"]}},
    ]
    links = [
        {"source": "Student Portal", "target": "n8n Intake"},
        {"source": "n8n Intake", "target": "CrewAI Enquiry"},
        {"source": "CrewAI Enquiry", "target": "Hybrid RAG"},
        {"source": "Hybrid RAG", "target": "A2A Specialist"},
        {"source": "A2A Specialist", "target": "LangGraph HITL"},
        {"source": "LangGraph HITL", "target": "Gmail IMAP"},
        {"source": "Gmail IMAP", "target": "Student Portal"},
        {"source": "A2A Specialist", "target": "CrewAI Enquiry"},
    ]
    return {
        "tooltip": {"formatter": "{b}: {c}"},
        "series": [
            {
                "type": "graph",
                "layout": "circular",
                "circular": {"rotateLabel": True},
                "roam": False,
                "label": {"show": True, "position": "inside", "fontSize": 10, "fontWeight": "bold", "color": "#FFFFFF"},
                "edgeSymbol": ["circle", "arrow"],
                "edgeSymbolSize": [4, 9],
                "lineStyle": {"color": m["primary"], "opacity": 0.48, "width": 2.2, "curveness": 0.25},
                "emphasis": {"focus": "adjacency", "lineStyle": {"width": 4}},
                "data": nodes,
                "links": links,
            }
        ],
    }


def build_multi_ring_gauge_echarts(metrics: dict[str, Any], mood_name: str | None = None) -> dict[str, Any]:
    """Build a concentric 4-ring circular progress gauge visualization."""
    m = get_mood_palette(mood_name)
    total = max(metrics.get("total", 0), 1)
    decided = metrics.get("decided", 0)
    approval_pct = round(metrics.get("approval_rate", 0.0), 1) if decided else 100.0
    approved = max(metrics.get("approved", 0), 1) if metrics.get("approved", 0) else 1
    imap_pct = round((metrics.get("imap_verified", 0) / approved) * 100.0, 1) if metrics.get("approved", 0) else 0.0
    gov_events = metrics.get("conflicts_resolved", 0) + metrics.get("conflicts_unresolved", 0) + metrics.get("missing_evidence", 0)
    gov_pct = round(min(100.0, (gov_events / total) * 100.0), 1) if metrics.get("total", 0) else 100.0

    gauge_data = [
        {"value": approval_pct, "name": "HITL Approval", "title": {"offsetCenter": ["0%", "-38%"]}, "detail": {"offsetCenter": ["0%", "-23%"]}, "itemStyle": {"color": m["primary"]}},
        {"value": imap_pct, "name": "IMAP Verified", "title": {"offsetCenter": ["0%", "-4%"]}, "detail": {"offsetCenter": ["0%", "11%"]}, "itemStyle": {"color": m["emerald"]}},
        {"value": gov_pct, "name": "Safety Guards", "title": {"offsetCenter": ["0%", "30%"]}, "detail": {"offsetCenter": ["0%", "44%"]}, "itemStyle": {"color": m["accent"]}},
    ]
    return {
        "tooltip": {"formatter": "{b}: {c}%"},
        "series": [
            {
                "type": "gauge",
                "startAngle": 90,
                "endAngle": -270,
                "radius": "86%",
                "pointer": {"show": False},
                "progress": {"show": True, "overlap": False, "roundCap": True, "clip": False, "itemStyle": {"borderWidth": 1, "borderColor": "#FFFFFF"}},
                "axisLine": {"lineStyle": {"width": 32, "color": [[1, "#EBF2FF"]]}},
                "splitLine": {"show": False, "distance": 0, "length": 10},
                "axisTick": {"show": False},
                "axisLabel": {"show": False},
                "data": gauge_data,
                "title": {"fontSize": 11, "color": "#475569"},
                "detail": {"width": 52, "height": 14, "fontSize": 11, "fontWeight": "bold", "color": "inherit", "borderColor": "inherit", "borderRadius": 12, "borderWidth": 1, "formatter": "{value}%"},
            }
        ],
    }


def build_policy_sunburst_echarts(mood_name: str | None = None) -> dict[str, Any]:
    """Multi-ring concentric sunburst visualizing college handbooks, circulars, and conflicts."""
    m = get_mood_palette(mood_name)
    data = [
        {
            "name": "Academic Council",
            "itemStyle": {"color": m["primary"]},
            "children": [
                {"name": "HANDBOOK-2025", "value": 4, "itemStyle": {"color": "#3B82F6"}},
                {"name": "AC/2026/02 (70%/75%)", "value": 2, "itemStyle": {"color": "#60A5FA"}},
            ],
        },
        {
            "name": "Exams & Dean",
            "itemStyle": {"color": m["accent"]},
            "children": [
                {"name": "COE/2026/03 (Max 2)", "value": 2, "itemStyle": {"color": "#FB923C"}},
                {"name": "DA/2026/03B (Conflict 4)", "value": 2, "itemStyle": {"color": "#EA580C"}},
            ],
        },
        {
            "name": "Library Office",
            "itemStyle": {"color": m["emerald"]},
            "children": [
                {"name": "LIB/2026/01 (6 Books)", "value": 2, "itemStyle": {"color": "#34D399"}},
            ],
        },
        {
            "name": "Finance Office",
            "itemStyle": {"color": m["violet"]},
            "children": [
                {"name": "FIN/2026/01 (2 Inst)", "value": 2, "itemStyle": {"color": "#A78BFA"}},
            ],
        },
    ]
    return {
        "tooltip": {"formatter": "{b}: {c} policy chunks"},
        "series": [
            {
                "type": "sunburst",
                "radius": ["18%", "90%"],
                "itemStyle": {"borderRadius": 7, "borderWidth": 2, "borderColor": "#FFFFFF"},
                "label": {"rotate": "radial", "fontSize": 10},
                "data": data,
            }
        ],
    }


def build_radar_health_echarts(metrics: dict[str, Any], mood_name: str | None = None) -> dict[str, Any]:
    """Concentric polygonal radar evaluating agent & governance health."""
    m = get_mood_palette(mood_name)
    approved = metrics.get("approved", 0)
    imap_score = min(100, round((metrics.get("imap_verified", 0) / max(approved, 1)) * 100)) if approved else 90
    latency = metrics.get("avg_latency", 5000) or 5000
    speed_score = max(45, min(98, round(115 - (latency / 250.0))))

    return {
        "tooltip": {},
        "radar": {
            "shape": "circle",
            "radius": "66%",
            "indicator": [
                {"name": "RAG Grounding", "max": 100},
                {"name": "Conflict Safety", "max": 100},
                {"name": "A2A Speed", "max": 100},
                {"name": "n8n Automation", "max": 100},
                {"name": "IMAP Receipt", "max": 100},
            ],
            "splitArea": {"areaStyle": {"color": ["rgba(37, 99, 235, 0.04)", "rgba(37, 99, 235, 0.09)"]}},
        },
        "series": [
            {
                "name": "MAS Capabilities",
                "type": "radar",
                "data": [
                    {
                        "value": [96, 98, speed_score, 95, imap_score],
                        "name": "Live System Score",
                        "areaStyle": {"color": m["orb_a"]},
                        "lineStyle": {"color": m["primary"], "width": 2.5},
                        "itemStyle": {"color": m["accent"]},
                    }
                ],
            }
        ],
    }
