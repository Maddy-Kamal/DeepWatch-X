# =============================================================
# DeepWatch-Pro — dashboard/components/metrics.py
# KPI cards + occupancy trend + alert breakdown charts.
# =============================================================
import streamlit as st
import pandas as pd
import altair as alt


ALERT_COLORS = {
    "LOITERING": "#F59E0B",
    "RUNNING":   "#FB7185",
    "CROWD":     "#FB923C",
    "INTRUSION": "#EF4444",
}


def render_kpi_cards(status: dict, summary: dict, occupancy: list):
    current_occ = occupancy[-1]["person_count"] if occupancy else 0
    active_session = status.get("active_session")

    st.metric("Total Alerts", summary.get("total", 0))
    st.metric("Active Session", f"#{active_session}" if active_session else "None")
    st.metric("Total Sessions", status.get("total_sessions", 0))
    st.metric("Current Occupancy", current_occ)


def render_occupancy_chart(occupancy: list):
    st.markdown("**Occupancy Trend**")
    if not occupancy:
        st.info("No occupancy data yet.")
        return

    df = pd.DataFrame(occupancy)
    df["timestamp"] = pd.to_datetime(df["timestamp"])

    chart = (
        alt.Chart(df)
        .mark_area(
            line={"color": "#3B82F6"},
            color=alt.Gradient(
                gradient="linear",
                stops=[
                    alt.GradientStop(color="#3B82F6", offset=0),
                    alt.GradientStop(color="#0B1220", offset=1),
                ],
                x1=1, x2=1, y1=1, y2=0,
            ),
        )
        .encode(
            x=alt.X("timestamp:T", title=None),
            y=alt.Y("person_count:Q", title="Persons"),
        )
        .properties(height=260)
    )
    st.altair_chart(chart, use_container_width=True)


def render_alert_breakdown_chart(summary: dict):
    st.markdown("**Alert Breakdown**")
    rows = [{"type": k, "count": summary.get(k, 0)} for k in ALERT_COLORS]

    if sum(r["count"] for r in rows) == 0:
        st.info("No alerts recorded yet.")
        return

    df = pd.DataFrame(rows)
    chart = (
        alt.Chart(df)
        .mark_bar()
        .encode(
            x=alt.X("count:Q", title="Count"),
            y=alt.Y("type:N", title=None, sort="-x"),
            color=alt.Color(
                "type:N",
                scale=alt.Scale(
                    domain=list(ALERT_COLORS.keys()),
                    range=list(ALERT_COLORS.values()),
                ),
                legend=None,
            ),
        )
        .properties(height=260)
    )
    st.altair_chart(chart, use_container_width=True)
