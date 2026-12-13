"""Customer Intelligence page (RFM, frequency, value)."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ci.dashboard import components, database, formatting, queries
from ci.dashboard.config import SEGMENT_DESCRIPTIONS, SEGMENT_ORDER


def _row(spec) -> dict:
    df = database.query(*spec)
    return {} if df.empty else df.iloc[0].to_dict()


def render() -> None:
    components.page_header(
        "Customer Intelligence",
        "Rule-based RFM segmentation, purchase frequency and customer value proxies.",
    )

    ck = _row(queries.customer_kpis())
    ok = _row(queries.overview_kpis())
    components.kpi_grid([
        {"label": "Purchasing customers", "value": formatting.number(ck.get("purchasers")),
         "help": "≥1 qualifying order"},
        {"label": "Repeat purchase rate", "value": formatting.percent_fraction(ok.get("repeat_rate")),
         "help": "2+ orders"},
        {"label": "Avg lifetime value", "value": formatting.money(ck.get("avg_monetary"), compact=True),
         "help": "Net monetary per purchaser"},
        {"label": "Avg order frequency", "value": formatting.decimal(ck.get("avg_frequency"), 2),
         "help": "Orders per purchaser"},
        {"label": "Avg recency", "value": f"{formatting.number(ck.get('avg_recency_days'), 0)} d",
         "help": "Days since last purchase"},
        {"label": "Avg order value", "value": formatting.money(ck.get("avg_order_value"))},
    ], columns=3)

    seg = database.query(*queries.rfm_segments())
    present = [s for s in SEGMENT_ORDER if s in set(seg["segment_label"])]
    with st.sidebar:
        st.markdown("---")
        st.caption("Customer filters")
        selected = st.multiselect("RFM segments", present, default=present)

    view = seg[seg["segment_label"].isin(selected)] if selected else seg

    col1, col2 = st.columns([3, 2], gap="large")
    with col1:
        v = view.sort_values("customers")
        fig = go.Figure(go.Bar(x=v["customers"], y=v["segment_label"], orientation="h",
                               marker_color="#2563EB"))
        fig.update_xaxes(title_text="customers")
        components.chart(fig, height=400, title="Customers by RFM segment")
    with col2:
        freq = database.query(*queries.frequency_distribution())
        fig = go.Figure(go.Bar(x=freq["frequency_bucket"], y=freq["customers"],
                               marker_color="#0EA5E9"))
        fig.update_xaxes(title_text="qualifying orders")
        fig.update_yaxes(title_text="customers")
        components.chart(fig, height=400, title="Purchase frequency distribution")

    col3, col4 = st.columns(2, gap="large")
    with col3:
        rec = database.query(*queries.recency_distribution())
        fig = go.Figure(go.Bar(x=rec["bucket"], y=rec["customers"], marker_color="#14B8A6"))
        fig.update_xaxes(title_text="days since last purchase")
        fig.update_yaxes(title_text="customers")
        components.chart(fig, height=340, title="Recency distribution")
    with col4:
        ltv = database.query(*queries.ltv_deciles())
        fig = go.Figure(go.Bar(x=ltv["monetary_decile"], y=ltv["avg_value"],
                               marker_color="#8B5CF6"))
        fig.update_xaxes(title_text="spend decile (10 = highest)")
        fig.update_yaxes(title_text="avg net value ($)", tickprefix="$")
        components.chart(fig, height=340, title="Lifetime value by spend decile")

    components.section("Segment profiles", "Averages across purchasers in each segment.")
    summary = database.query(*queries.rfm_segment_summary())
    if selected:
        summary = summary[summary["segment_label"].isin(selected)]
    summary = summary.copy()
    summary["description"] = summary["segment_label"].map(SEGMENT_DESCRIPTIONS).fillna("")
    show = summary.rename(columns={
        "segment_label": "Segment", "customers": "Customers",
        "avg_recency_days": "Avg recency (d)", "avg_frequency": "Avg orders",
        "avg_monetary": "Avg net value ($)", "total_monetary": "Total net value ($)",
        "description": "Profile",
    })
    components.table(show, height=430)
    components.insight(
        "Segments are deterministic RFM business rules (see docs/ANALYTICS_METHODOLOGY.md), "
        "not cluster outputs. Recency is the strongest differentiator in this dataset."
    )