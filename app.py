"""Customer Intelligence — Streamlit BI application.

Run from the repository root:

    streamlit run app.py

Design: dark navy sidebar, light workspace, restrained enterprise styling.
All data is read from the existing DuckDB warehouse; nothing is recomputed or
retrained here.
"""
from __future__ import annotations

import streamlit as st

from ci.dashboard import config, database, styles
from ci.dashboard.pages import (
    churn, customers, geography, overview, products, quality, retention, revenue,
)

PAGE_MODULES = {
    "overview": overview,
    "revenue": revenue,
    "customers": customers,
    "retention": retention,
    "products": products,
    "geography": geography,
    "churn": churn,
    "quality": quality,
}


def main() -> None:
    st.set_page_config(
        page_title=f"{config.APP_TITLE} · Analytics",
        page_icon="📊",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    styles.inject_css()

    with st.sidebar:
        st.markdown(
            f'<div class="ci-app-title">{config.APP_TITLE}</div>'
            f'<div class="ci-app-sub">{config.APP_SUBTITLE}</div>',
            unsafe_allow_html=True,
        )
        st.markdown("---")
        labels = [label for _, label, _ in config.PAGES]
        choice = st.radio("Navigation", labels, index=0, label_visibility="collapsed")
        st.markdown("---")
        if st.button("Refresh data", width="stretch"):
            database.clear_caches()
            st.rerun()
        st.caption("Synthetic data · theLook eCommerce · USD")

    key = next(k for k, label, _ in config.PAGES if label == choice)
    PAGE_MODULES[key].render()


if __name__ == "__main__":
    main()