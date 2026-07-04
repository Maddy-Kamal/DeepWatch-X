# =============================================================
# DeepWatch-Pro — dashboard/app.py
# DeepWatch X — Streamlit Command Dashboard
# =============================================================
import os
import sys
import time

import streamlit as st
import streamlit.components.v1 as components

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

from components.theme import load_theme
from components.header import render_header
from components.sidebar import render_sidebar
from components.metrics import (
    render_kpi_cards,
    render_occupancy_chart,
    render_alert_breakdown_chart,
)
from components.footer import render_footer
import utils


st.set_page_config(
    page_title="DeepWatch X",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

load_theme()

status       = utils.fetch_status()
video_health = utils.fetch_video_health()
summary      = utils.fetch_alert_summary()
alerts       = utils.fetch_alerts(limit=15)
sessions     = utils.fetch_sessions()
occupancy    = utils.fetch_occupancy(limit=100)

render_header(status, video_health)
render_sidebar(status)

col_video, col_kpi = st.columns([2, 1])

with col_video:
    st.markdown("### 📹 Live Camera Feed")
    video_html = f"""
        <div style="border:1px solid #2B3A55;border-radius:14px;
                    overflow:hidden;background:#111827;">
            <img src="{utils.VIDEO_STREAM_URL}"
                 style="width:100%;display:block;" />
        </div>
    """
    components.html(video_html, height=420)

with col_kpi:
    st.markdown("### 📊 Key Metrics")
    render_kpi_cards(status, summary, occupancy)

st.markdown("### 📈 Occupancy & Alert Analytics")
col_occ, col_breakdown = st.columns(2)

with col_occ:
    render_occupancy_chart(occupancy)

with col_breakdown:
    render_alert_breakdown_chart(summary)

st.markdown("### 🚨 Alert Timeline")
if alerts:
    st.dataframe(
        alerts,
        use_container_width=True,
        hide_index=True,
        column_order=["id", "timestamp", "alert_type", "track_id", "message", "session_id"],
    )
else:
    st.info("No alerts recorded yet.")

st.markdown("### 🗂️ Session History")
if sessions:
    st.dataframe(
        sessions,
        use_container_width=True,
        hide_index=True,
        column_order=["id", "started_at", "ended_at", "total_alerts_logged", "notes"],
    )
else:
    st.info("No sessions recorded yet.")

render_footer()

time.sleep(config.REFRESH_INTERVAL_SECONDS)
st.rerun()
