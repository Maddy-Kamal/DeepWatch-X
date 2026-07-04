# =============================================================
# DeepWatch-Pro — dashboard/components/header.py
# Hero banner + live status pills (API / Database / Camera / AI)
# =============================================================
import os
import sys

import streamlit as st

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import config


def _pill(label, ok, ok_text="ONLINE", bad_text="OFFLINE", css_class_bad="danger"):
    cls = "online" if ok else css_class_bad
    text = ok_text if ok else bad_text
    return f'<span class="{cls}" style="margin-right:18px;">\u25cf {label}: {text}</span>'


def render_header(status: dict, video_health: dict):
    reachable  = status.get("_reachable", False)
    db_ok      = status.get("database_ok", False)
    ai_loaded  = status.get("ai_model_loaded", False)
    video_live = video_health.get("live", False)

    api_pill = _pill("API", reachable)

    db_pill = _pill(
        "Database", reachable and db_ok,
        bad_text="DEGRADED" if reachable else "OFFLINE",
    )

    video_pill = _pill(
        "Camera", video_live,
        bad_text="NO SIGNAL",
    )

    ai_pill = _pill(
        "AI Engine", reachable and ai_loaded,
        bad_text="NOT LOADED" if reachable else "NOT REPORTED",
        css_class_bad="danger" if reachable else "warning",
    )

    html = f"""
    <div class="hero">
        <h1 style="margin:0;">DeepWatch X</h1>
        <p style="color:#94A3B8;margin-top:4px;">
            AI-Based Intelligent Surveillance Platform
        </p>
        <div style="display:flex;gap:4px;margin-top:14px;flex-wrap:wrap;font-size:0.95rem;">
            {api_pill}{db_pill}{video_pill}{ai_pill}
        </div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)
