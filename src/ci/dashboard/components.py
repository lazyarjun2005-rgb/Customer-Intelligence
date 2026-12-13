"""Reusable UI components (KPI cards, headers, charts, tables, banners)."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from ci.dashboard.styles import apply_theme


def page_header(title: str, subtitle: str = "") -> None:
    st.markdown(f'<div class="ci-page-title">{title}</div>', unsafe_allow_html=True)
    if subtitle:
        st.markdown(f'<div class="ci-page-sub">{subtitle}</div>', unsafe_allow_html=True)


def section(title: str, subtitle: str = "") -> None:
    st.markdown(f'<div class="ci-section">{title}</div>', unsafe_allow_html=True)
    if subtitle:
        st.markdown(f'<div class="ci-section-sub">{subtitle}</div>', unsafe_allow_html=True)


def insight(text: str) -> None:
    st.markdown(f'<div class="ci-insight">{text}</div>', unsafe_allow_html=True)


def warning(text: str) -> None:
    st.markdown(f'<div class="ci-warning">{text}</div>', unsafe_allow_html=True)


def pill(text: str) -> None:
    st.markdown(f'<span class="ci-pill">{text}</span>', unsafe_allow_html=True)


def _card_html(label: str, value: str, help_text: str | None) -> str:
    help_html = f'<div class="ci-kpi-help">{help_text}</div>' if help_text else ""
    return (
        f'<div class="ci-kpi">'
        f'<div class="ci-kpi-label">{label}</div>'
        f'<div class="ci-kpi-value">{value}</div>'
        f'{help_html}</div>'
    )


def kpi_grid(items: list[dict], columns: int = 4) -> None:
    """items: [{'label','value','help'?}, ...] rendered as a responsive grid."""
    for start in range(0, len(items), columns):
        chunk = items[start:start + columns]
        cols = st.columns(len(chunk), gap="small")
        for col, item in zip(cols, chunk):
            with col:
                st.markdown(
                    _card_html(item["label"], item["value"], item.get("help")),
                    unsafe_allow_html=True,
                )
        st.write("")


def chart(fig, *, height: int = 360, title: str | None = None) -> None:
    apply_theme(fig, height=height, title=title)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def table(df: pd.DataFrame, *, height: int | None = None, hide_index: bool = True) -> None:
    st.dataframe(df, width="stretch", hide_index=hide_index, height=height)