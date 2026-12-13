"""Geography & Acquisition page."""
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
        "Geography & Acquisition",
        "Revenue and customers by country and acquisition channel. Country values are "
        "preserved exactly as recorded (variant spellings are not merged).",
    )

    cp = database.query(*queries.country_performance())
    tp = database.query(*queries.traffic_performance())
    total_rev = float(cp["net_sales"].sum()) or 1.0
    top_country = cp.iloc[0] if len(cp) else {}
    top_channel = tp.iloc[0] if len(tp) else {}

    components.kpi_grid([
        {"label": "Countries", "value": formatting.number(len(cp))},
        {"label": "Top market", "value": top_country.get("country", "—"),
         "help": formatting.money(top_country.get("net_sales"), compact=True)},
        {"label": "Top market share",
         "value": formatting.percent_fraction(top_country.get("net_sales", 0) / total_rev)},
        {"label": "Top channel", "value": top_channel.get("traffic_source", "—"),
         "help": formatting.money(top_channel.get("net_sales"), compact=True)},
    ], columns=4)

    countries = cp["country"].tolist()
    channels = tp["traffic_source"].tolist()
    with st.sidebar:
        st.markdown("---")
        st.caption("Geography filters")
        sel_country = st.multiselect("Country", countries, default=countries)
        sel_channel = st.multiselect("Traffic source", channels, default=channels)

    cview = cp[cp["country"].isin(sel_country)]
    tview = tp[tp["traffic_source"].isin(sel_channel)]

    col1, col2 = st.columns(2, gap="large")
    with col1:
        v = cview.sort_values("net_sales").tail(15)
        fig = go.Figure(go.Bar(x=v["net_sales"], y=v["country"], orientation="h",
                               marker_color="#2563EB"))
        fig.update_xaxes(title_text="net sales ($)", tickprefix="$", tickformat="~s")
        components.chart(fig, height=420, title="Net revenue by country (top 15)")
    with col2:
        v = cview.sort_values("customers").tail(15)
        fig = go.Figure(go.Bar(x=v["customers"], y=v["country"], orientation="h",
                               marker_color="#0EA5E9"))
        fig.update_xaxes(title_text="customers")
        components.chart(fig, height=420, title="Customers by country (top 15)")

    col3, col4 = st.columns(2, gap="large")
    with col3:
        v = tview.sort_values("net_sales")
        fig = go.Figure(go.Bar(x=v["net_sales"], y=v["traffic_source"], orientation="h",
                               marker_color="#14B8A6"))
        fig.update_xaxes(title_text="net sales ($)", tickprefix="$", tickformat="~s")
        components.chart(fig, height=320, title="Net revenue by acquisition channel")
    with col4:
        v = tview.sort_values("repeat_purchase_rate")
        fig = go.Figure(go.Bar(x=v["repeat_purchase_rate"] * 100, y=v["traffic_source"],
                               orientation="h", marker_color="#8B5CF6"))
        fig.update_xaxes(title_text="repeat purchase rate %", ticksuffix="%")
        components.chart(fig, height=320, title="Repeat purchase rate by channel")

    components.section("Acquisition trend", "New vs returning customers per month (full history).")
    bounds = _row(queries.month_bounds())
    acq = database.query(*queries.acquisition_trend(str(bounds.get("min_month")),
                                                    str(bounds.get("max_month"))))
    fig = go.Figure()
    fig.add_bar(x=acq["month"], y=acq["new_customers"], name="New", marker_color="#2563EB")
    fig.add_bar(x=acq["month"], y=acq["returning_customers"], name="Returning",
                marker_color="#93C5FD")
    fig.update_layout(barmode="stack")
    fig.update_yaxes(title_text="customers")
    components.chart(fig, height=320, title="Monthly acquisition — new vs returning")
    components.insight(
        "Repeat-purchase rates are nearly identical across channels in this synthetic data; "
        "channel choice does not meaningfully differentiate loyalty here. Country labels such as "
        "'España' and 'Spain' are kept separate on purpose."
    )