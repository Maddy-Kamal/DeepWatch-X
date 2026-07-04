import streamlit as st
from pathlib import Path

def load_theme():
    """
    Load the global DeepWatch X stylesheet.
    """

    css_path = Path(__file__).parent.parent / "assets" / "styles.css"

    if css_path.exists():
        with open(css_path, "r", encoding="utf-8") as css:
            st.markdown(
                f"<style>{css.read()}</style>",
                unsafe_allow_html=True
            )