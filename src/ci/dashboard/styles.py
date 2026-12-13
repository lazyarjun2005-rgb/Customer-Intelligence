"""Visual styling: global CSS (dark navy sidebar / light workspace) + Plotly theme."""
from __future__ import annotations

import streamlit as st

from ci.dashboard.config import CHART_COLORWAY, COLORS

_FONT = "Inter, -apple-system, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif"

_CSS = f"""
<style>
:root {{
  --ci-bg: {COLORS['bg']};
  --ci-card: {COLORS['card']};
  --ci-border: {COLORS['border']};
  --ci-text: {COLORS['text']};
  --ci-muted: {COLORS['muted']};
  --ci-accent: {COLORS['accent']};
  --ci-navy: {COLORS['navy']};
}}

html, body, [class*="css"] {{ font-family: {_FONT}; }}

/* Workspace */
[data-testid="stAppViewContainer"] {{ background: var(--ci-bg); }}
[data-testid="stHeader"] {{ background: transparent; }}
.block-container {{ padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1420px; }}

/* Sidebar */
[data-testid="stSidebar"] {{
  background: var(--ci-navy);
  border-right: 1px solid #1E293B;
}}
[data-testid="stSidebar"] * {{ color: {COLORS['sidebar_text']}; }}
[data-testid="stSidebar"] .block-container {{ padding-top: 1.2rem; }}
[data-testid="stSidebar"] hr {{ border-color: #1E293B; }}
[data-testid="stSidebar"] .stRadio label {{ font-size: 0.92rem; }}
[data-testid="stSidebar"] [data-baseweb="radio"] {{ margin-bottom: 2px; }}

/* Typography */
h1, h2, h3, h4 {{ color: var(--ci-text); letter-spacing: -0.01em; }}
.ci-app-title {{ font-size: 1.25rem; font-weight: 700; color: #F8FAFC; margin: 0; }}
.ci-app-sub {{ font-size: 0.78rem; color: {COLORS['sidebar_muted']}; margin: 0 0 0.2rem 0; }}
.ci-page-title {{ font-size: 1.6rem; font-weight: 700; margin: 0 0 0.15rem 0; }}
.ci-page-sub {{ font-size: 0.92rem; color: var(--ci-muted); margin: 0 0 1.1rem 0; }}
.ci-section {{ font-size: 1.02rem; font-weight: 650; color: var(--ci-text);
              margin: 1.4rem 0 0.55rem 0; }}
.ci-section-sub {{ font-size: 0.82rem; color: var(--ci-muted); margin: -0.35rem 0 0.6rem 0; }}

/* KPI cards */
.ci-kpi {{
  background: var(--ci-card);
  border: 1px solid var(--ci-border);
  border-radius: 12px;
  padding: 0.85rem 1rem 0.9rem 1rem;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
  height: 100%;
}}
.ci-kpi-label {{ font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.06em;
                 color: var(--ci-muted); font-weight: 600; margin-bottom: 0.35rem; }}
.ci-kpi-value {{ font-size: 1.5rem; font-weight: 700; color: var(--ci-text); line-height: 1.15; }}
.ci-kpi-help {{ font-size: 0.72rem; color: var(--ci-muted); margin-top: 0.3rem; }}

/* Insight & warning boxes */
.ci-insight {{
  background: #F1F5F9; border-left: 3px solid var(--ci-accent);
  border-radius: 8px; padding: 0.7rem 0.9rem; font-size: 0.86rem;
  color: #334155; margin: 0.2rem 0 0.9rem 0;
}}
.ci-warning {{
  background: {COLORS['warning_bg']}; border: 1px solid #FDE68A;
  border-left: 4px solid {COLORS['warning']};
  border-radius: 8px; padding: 0.8rem 1rem; font-size: 0.9rem;
  color: #78350F; font-weight: 600; margin: 0.2rem 0 1rem 0;
}}
.ci-pill {{
  display: inline-block; padding: 0.12rem 0.55rem; border-radius: 999px;
  font-size: 0.72rem; font-weight: 600; background: {COLORS['accent_soft']};
  color: #1D4ED8;
}}

/* Tables */
[data-testid="stDataFrame"] {{ border: 1px solid var(--ci-border); border-radius: 10px; }}

/* Buttons */
.stButton > button {{
  border-radius: 8px; border: 1px solid var(--ci-border);
  background: var(--ci-card); color: var(--ci-text); font-weight: 600;
}}
.stButton > button:hover {{ border-color: var(--ci-accent); color: var(--ci-accent); }}
</style>
"""


def inject_css() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)


def apply_theme(fig, *, height: int = 360, title: str | None = None):
    """Apply the shared, restrained Plotly theme to a figure."""
    fig.update_layout(
        template="plotly_white",
        colorway=CHART_COLORWAY,
        font=dict(family=_FONT, size=13, color=COLORS["text"]),
        margin=dict(l=8, r=12, t=52 if title else 20, b=8),
        height=height,
        title=dict(text=title or "", x=0, xanchor="left",
                   font=dict(size=15, color=COLORS["text"])) if title else None,
        plot_bgcolor="white",
        paper_bgcolor="white",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0,
                    font=dict(size=11)),
        hoverlabel=dict(bgcolor="white", font_size=12,
                        bordercolor=COLORS["border"]),
    )
    fig.update_xaxes(gridcolor="#EEF2F7", linecolor=COLORS["border"], zeroline=False)
    fig.update_yaxes(gridcolor="#EEF2F7", linecolor=COLORS["border"], zeroline=False)
    return fig