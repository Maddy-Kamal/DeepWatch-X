# =============================================================
# DeepWatch-Pro — dashboard/components/sidebar.py
# Session controls + system configuration panel.
# =============================================================
import os
import sys

import streamlit as st

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import config
import utils


def render_sidebar(status: dict):
    with st.sidebar:
        st.markdown("## Session Control")

        active_session = status.get("active_session")
        reachable = status.get("_reachable", False)

        if not reachable:
            st.warning("API unreachable — session controls disabled.")
        elif active_session:
            st.success(f"Active Session #{active_session}")
            if st.button("End Session", use_container_width=True):
                result = utils.end_session()
                if result.get("success"):
                    st.toast("Session ended.")
                else:
                    st.error(result.get("message", "Could not end session."))
                st.rerun()
        else:
            notes = st.text_input("Session notes", placeholder="Optional")
            if st.button("Start Session", use_container_width=True):
                result = utils.start_session(notes=notes or None)
                if result.get("success"):
                    st.toast("Session started.")
                else:
                    st.error(result.get("message", "Could not start session."))
                st.rerun()

        st.markdown("---")
        st.markdown("## System Configuration")
        st.caption(f"Crowd threshold: **{config.CROWD_THRESHOLD} persons**")
        st.caption(f"Loitering trigger: **{config.LOITERING_TIME_SECONDS}s**")
        st.caption(f"Running trigger: **{config.RUNNING_SPEED_THRESHOLD}px/s**")
        st.caption(f"Alert cooldown: **{config.ALERT_COOLDOWN_SECONDS}s**")

        zone_state = "Enabled" if config.RESTRICTED_ZONE_ENABLED else "Disabled"
        st.caption(f"Restricted zone: **{zone_state}**")

        st.markdown("---")
        st.caption(f"Refresh interval: {config.REFRESH_INTERVAL_SECONDS}s")

        st.markdown("---")
        st.markdown("## System Power")
        _render_stop_control(reachable)


def _render_stop_control(reachable: bool):
    """Stop System control. Requires an explicit confirmation checkbox
    before the button is enabled, so a stray click can't shut down the
    camera, API, and dashboard by accident."""
    if not reachable:
        st.caption("Unavailable while the API is unreachable.")
        return

    confirm = st.checkbox("Confirm full shutdown")
    if st.button(
        "Stop System",
        use_container_width=True,
        type="primary",
        disabled=not confirm,
    ):
        result = utils.stop_system()
        if result.get("success"):
            st.warning(
                "Shutdown requested. The camera, API, and dashboard "
                "are stopping now — this page will stop updating shortly."
            )
        else:
            st.error(result.get("message", "Could not send shutdown request."))
