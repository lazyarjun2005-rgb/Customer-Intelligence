"""Revenue Analytics page."""
from __future__ import annotations

from datetime import date

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ci.dashboard import components, database, formatting, queries


def _row(spec) -> dict:
    df = database.query(*spec)
    return {} if df.empty else df.iloc[0].to_dict()


def render() -> None:
    components.page_header(
        "Revenue Analytics",
        "Gross sales, returns, cancellations and net revenue. Cancelled orders are excluded "
        "from gross; returns are valued at the item sale price.",
    )

    bounds = _row(queries.month_bounds())
    min_m, max_m = bounds.get("min_month"), bounds.get("max_month")
    if not min_m:
        st.info("No revenue data available.")
        return
    # Normalise to plain dates so the slider options and value share one type.
    min_m = pd.Timestamp(min_m).date()
    max_m = pd.Timestamp(max_m).date()

    with st.sidebar:
        st.markdown("---")
        st.caption("Revenue filters")
        start, end = st.select_slider(
            "Month range",
            options=_months_between(min_m, max_m),
            value=(min_m, max_m),
            format_func=lambda d: d.strftime("%b %Y"),
        )

    k = _row(queries.revenue_kpis(str(start), str(end)))
    components.kpi_grid([
        {"label": "Gross revenue", "value": formatting.money(k.get("gross_sales"), compact=True),
         "help": "Before returns"},
        {"label": "Returns", "value": formatting.money(k.get("returned_value"), compact=True),
         "help": "Returned item value"},
        {"label": "Cancelled", "value": formatting.money(k.get("cancelled_value"), compact=True),
         "help": "Never-realised value"},
        {"label": "Net revenue", "value": formatting.money(k.get("net_sales"), compact=True),
         "help": "Gross less returns"},
        {"label": "Orders", "value": formatting.number(k.get("orders")),
         "help": "Qualifying orders in range"},
        {"label": "Average order value", "value": formatting.money(k.get("avg_order_value"))},
        {"label": "Return rate", "value": formatting.percent_fraction(k.get("return_rate")),
         "help": "Returns / gross"},
    ], columns=4)

    rev = database.query(*queries.monthly_revenue(str(start), str(end)))

    col1, col2 = st.columns([3, 2], gap="large")
    with col1:
        fig = go.Figure()
        fig.add_bar(x=rev["month"], y=rev["gross_sales"], name="Gross", marker_color="#CBD5E1")
        fig.add_bar(x=rev["month"], y=rev["net_sales"], name="Net", marker_color="#2563EB")
        fig.update_layout(barmode="overlay")
        fig.update_yaxes(tickprefix="$", tickformat="~s")
        components.chart(fig, height=340, title="Monthly gross vs net revenue")
    with col2:
        fig = go.Figure()
        fig.add_bar(x=rev["month"], y=rev["returned_value"], name="Returns",
                    marker_color="#F59E0B")
        fig.add_bar(x=rev["month"], y=rev["cancelled_value"], name="Cancelled",
                    marker_color="#94A3B8")
        fig.update_layout(barmode="stack")
        fig.update_yaxes(tickprefix="$", tickformat="~s")
        components.chart(fig, height=340, title="Returns and cancellations")

    col3, col4 = st.columns(2, gap="large")
    with col3:
        fig = go.Figure(go.Scatter(x=rev["month"], y=rev["avg_order_value"], mode="lines",
                                   line=dict(color="#0EA5E9", width=2.5)))
        fig.update_yaxes(tickprefix="$")
        components.chart(fig, height=320, title="Average order value trend")
    with col4:
        fig = go.Figure(go.Bar(x=rev["month"], y=rev["revenue_growth_pct"],
                               marker_color=["#0E9F6E" if v >= 0 else "#E02424"
                                             for v in rev["revenue_growth_pct"].fillna(0)]))
        fig.update_yaxes(title_text="% month-over-month", ticksuffix="%")
        components.chart(fig, height=320, title="Net revenue growth (MoM)")

    components.section("Revenue by category", "Lifetime contribution (category table is not date-filtered).")
    cat = database.query(*queries.revenue_by_category())
    fig = go.Figure(go.Bar(x=cat["category"] + " · " + cat["department"],
                           y=cat["net_sales"], marker_color="#2563EB"))
    fig.update_yaxes(tickprefix="$", tickformat="~s")
    fig.update_xaxes(tickangle=-40)
    components.chart(fig, height=400, title="Net revenue by category and department")
    components.insight(
        "Returns are shown separately and are never netted into cancelled orders. "
        "Net revenue = gross − returns; cancelled value is excluded from gross."
    )


def _months_between(start: date, end: date) -> list[date]:
    out, y, m = [], start.year, start.month
    while (y, m) <= (end.year, end.month):
        out.append(date(y, m, 1))
        m += 1
        if m > 12:
            m, y = 1, y + 1
    return out or [start]