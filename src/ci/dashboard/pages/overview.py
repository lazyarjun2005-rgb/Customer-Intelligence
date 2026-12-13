"""Executive Overview page."""
from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from ci.dashboard import components, database, formatting, queries


def _row(spec) -> dict:
    df = database.query(*spec)
    return {} if df.empty else df.iloc[0].to_dict()


def render() -> None:
    components.page_header(
        "Executive Overview",
        "Headline performance for the synthetic theLook eCommerce dataset (USD).",
    )

    k = _row(queries.overview_kpis())
    components.kpi_grid([
        {"label": "Total revenue", "value": formatting.money(k.get("gross_revenue"), compact=True),
         "help": "Gross sales before returns"},
        {"label": "Net revenue", "value": formatting.money(k.get("net_revenue"), compact=True),
         "help": "Gross sales less returns"},
        {"label": "Total customers", "value": formatting.number(k.get("total_customers")),
         "help": "All registered users"},
        {"label": "Purchasing customers", "value": formatting.number(k.get("purchasing_customers")),
         "help": "At least one qualifying order"},
        {"label": "Qualifying orders", "value": formatting.number(k.get("total_orders")),
         "help": "Cancelled orders excluded"},
        {"label": "Average order value", "value": formatting.money(k.get("avg_order_value")),
         "help": "Net revenue / orders"},
        {"label": "Repeat purchase rate", "value": formatting.percent_fraction(k.get("repeat_rate")),
         "help": "Purchasers with 2+ orders"},
    ], columns=4)

    bounds = _row(queries.month_bounds())
    start, end = str(bounds.get("min_month")), str(bounds.get("max_month"))

    col1, col2 = st.columns([3, 2], gap="large")
    with col1:
        rev = database.query(*queries.monthly_revenue(start, end))
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=rev["month"], y=rev["gross_sales"], name="Gross",
                                 mode="lines", line=dict(color="#94A3B8", width=2)))
        fig.add_trace(go.Scatter(x=rev["month"], y=rev["net_sales"], name="Net", mode="lines",
                                 line=dict(color="#2563EB", width=2.5),
                                 fill="tozeroy", fillcolor="rgba(37,99,235,0.08)"))
        fig.update_yaxes(tickprefix="$", tickformat="~s")
        components.chart(fig, height=340, title="Monthly revenue — gross vs net")
    with col2:
        acq = database.query(*queries.acquisition_trend(start, end))
        fig = go.Figure()
        fig.add_bar(x=acq["month"], y=acq["new_customers"], name="New", marker_color="#2563EB")
        fig.add_bar(x=acq["month"], y=acq["returning_customers"], name="Returning",
                    marker_color="#93C5FD")
        fig.update_layout(barmode="stack")
        fig.update_yaxes(title_text="customers")
        components.chart(fig, height=340, title="Customer acquisition — new vs returning")

    col3, col4 = st.columns(2, gap="large")
    with col3:
        seg = database.query(*queries.rfm_segments())
        seg = seg.sort_values("customers")
        fig = go.Figure(go.Bar(x=seg["customers"], y=seg["segment_label"], orientation="h",
                               marker_color="#2563EB"))
        fig.update_xaxes(title_text="customers")
        components.chart(fig, height=380, title="RFM segment distribution (purchasers)")
    with col4:
        cat = database.query(*queries.revenue_by_category())
        cat = (cat.groupby("category", as_index=False)["net_sales"].sum()
                  .sort_values("net_sales", ascending=False).head(10).sort_values("net_sales"))
        fig = go.Figure(go.Bar(x=cat["net_sales"], y=cat["category"], orientation="h",
                               marker_color="#0EA5E9"))
        fig.update_xaxes(title_text="net sales ($)", tickprefix="$", tickformat="~s")
        components.chart(fig, height=380, title="Net revenue by category (top 10, lifetime)")

    # ---- Business summary from the actual data ----
    rk = _row(queries.revenue_kpis(start, end))
    top_cat = cat.iloc[-1]["category"] if len(cat) else "—"
    country = database.query(*queries.country_performance())
    top_country = country.iloc[0]["country"] if len(country) else "—"
    components.section("Business summary")
    components.insight(
        f"Across {formatting.number(k.get('total_orders'))} qualifying orders, the platform "
        f"generated <b>{formatting.money(k.get('net_revenue'), compact=True)}</b> in net revenue "
        f"from <b>{formatting.number(k.get('purchasing_customers'))}</b> purchasing customers. "
        f"The repeat-purchase rate is <b>{formatting.percent_fraction(k.get('repeat_rate'))}</b>, and "
        f"returns equal <b>{formatting.percent_fraction(rk.get('return_rate'))}</b> of gross sales. "
        f"<b>{top_cat}</b> is the leading product category by net revenue and "
        f"<b>{top_country}</b> is the largest market. Figures are synthetic and illustrative."
    )