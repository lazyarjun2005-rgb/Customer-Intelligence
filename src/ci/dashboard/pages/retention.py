"""Retention & Cohorts page."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ci.dashboard import components, database, formatting, queries


def _row(spec) -> dict:
    df = database.query(*spec)
    return {} if df.empty else df.iloc[0].to_dict()


def render() -> None:
    components.page_header(
        "Retention & Cohorts",
        "Acquisition-month cohorts and month-over-month retention. Month 0 is 100% by construction.",
    )

    rk = _row(queries.retention_kpis())
    ok = _row(queries.overview_kpis())
    components.kpi_grid([
        {"label": "Acquisition cohorts", "value": formatting.number(rk.get("cohorts")),
         "help": "First-purchase months"},
        {"label": "Month-1 retention", "value": formatting.percent_value(rk.get("m1_retention")),
         "help": "Avg across cohorts"},
        {"label": "Month-3 retention", "value": formatting.percent_value(rk.get("m3_retention"))},
        {"label": "Avg cohort size", "value": formatting.number(rk.get("avg_cohort_size"), 0),
         "help": "Customers"},
        {"label": "Repeat purchase rate", "value": formatting.percent_fraction(ok.get("repeat_rate"))},
    ], columns=5)

    with st.sidebar:
        st.markdown("---")
        st.caption("Retention filters")
        max_offset = st.slider("Months shown", 3, 24, 12, step=1)

    cm = database.query(*queries.cohort_matrix(max_offset))
    if cm.empty:
        st.info("No cohort data available.")
        return

    pivot = (cm.pivot_table(index="cohort_month", columns="month_offset",
                            values="retention_pct", aggfunc="first")
               .sort_index().tail(36))
    # Month 0 is exactly 100% (verified); keep as-is.
    x = [str(int(c)) for c in pivot.columns]
    y = [pd.Timestamp(d).strftime("%Y-%m") for d in pivot.index]
    fig = go.Figure(go.Heatmap(
        z=pivot.values, x=x, y=y, colorscale="Blues",
        colorbar=dict(title="retention %", ticksuffix="%"),
        hovertemplate="cohort %{y}<br>month %{x}<br>retention %{z:.1f}%<extra></extra>",
    ))
    fig.update_xaxes(title_text="months since acquisition")
    fig.update_layout(height=520)
    components.chart(fig, height=520, title="Cohort retention heatmap (%)")

    col1, col2 = st.columns(2, gap="large")
    with col1:
        curve = database.query(*queries.retention_curve(max_offset))
        fig = go.Figure(go.Scatter(x=curve["month_offset"], y=curve["avg_retention"],
                                   mode="lines+markers", line=dict(color="#2563EB", width=2.5)))
        fig.update_xaxes(title_text="months since acquisition")
        fig.update_yaxes(title_text="avg retention %", ticksuffix="%")
        components.chart(fig, height=320, title="Average retention curve")
    with col2:
        sizes = cm.drop_duplicates("cohort_month").sort_values("cohort_month").tail(36)
        fig = go.Figure(go.Bar(x=[pd.Timestamp(d).strftime("%Y-%m") for d in sizes["cohort_month"]],
                               y=sizes["cohort_size"], marker_color="#0EA5E9"))
        fig.update_xaxes(title_text="cohort")
        fig.update_yaxes(title_text="customers")
        components.chart(fig, height=320, title="Cohort sizes (new customers per month)")

    components.section("Repeat purchase analysis")
    dist = database.query(*queries.orders_distribution())
    fig = go.Figure(go.Bar(x=dist["n_orders"].astype(str), y=dist["customers"],
                           marker_color="#14B8A6"))
    fig.update_xaxes(title_text="qualifying orders per customer")
    fig.update_yaxes(title_text="customers")
    components.chart(fig, height=300, title="Distribution of orders per customer")
    components.insight(
        "Most purchasers buy exactly once in this synthetic dataset (maximum is four orders), "
        "so month-over-month retention decays quickly. Month 0 equals 100% for every cohort."
    )