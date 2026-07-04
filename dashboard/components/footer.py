# =============================================================
# DeepWatch-Pro — dashboard/components/footer.py
# =============================================================
from datetime import datetime

import streamlit as st


def render_footer():
    year = datetime.now().year
    st.markdown(
        f"""
        <div class="footer">
            DeepWatch X — AI-Based Intelligent Surveillance System &nbsp;|&nbsp;
            v2.0.0 &nbsp;|&nbsp; {year}
        </div>
        """,
        unsafe_allow_html=True,
    )
