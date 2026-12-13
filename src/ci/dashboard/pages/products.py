"""Product Analytics page."""
from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from ci.dashboard import components, database, formatting, queries


def _row(spec) -> dict:
    df = database.query(*spec)
    return {} if df.empty else df.iloc[0].to_dict()


def render() -> None:
    components.page_header(
        "Product Analytics",
        "Product and category performance. Margin uses inventory cost, where available.",
    )

    pk = _row(queries.product_kpis())
    components.kpi_grid([
        {"label": "Products with sales", "value": formatting.number(pk.get("products_with_sales"))},
        {"label": "Net sales", "value": formatting.money(pk.get("net_sales"), compact=True)},
        {"label": "Units sold (net)", "value": formatting.number(pk.get("net_units"))},
        {"label": "Gross margin", "value": formatting.money(pk.get("gross_margin"), compact=True)},
        {"label": "Avg margin %", "value": formatting.percent_value(pk.get("avg_margin_pct"))},
        {"label": "Avg return rate", "value": formatting.percent_fraction(pk.get("avg_return_rate"))},
    ], columns=3)

    cat_all = database.query(*queries.category_performance())
    dept_all = database.query(*queries.department_performance())
    cats = sorted(cat_all["category"].unique().tolist())
    depts = sorted(cat_all["department"].unique().tolist())

    with st.sidebar:
        st.markdown("---")
        st.caption("Product filters")
        sel_dept = st.multiselect("Department", depts, default=depts)
        sel_cat = st.multiselect("Category", cats, default=cats)

    cat = cat_all[cat_all["department"].isin(sel_dept) & cat_all["category"].isin(sel_cat)]

    col1, col2 = st.columns([3, 2], gap="large")
    with col1:
        the_cat = cat.sort_values("net_sales").tail(15)
        fig = go.Figure(go.Bar(x=the_cat["net_sales"],
                               y=the_cat["category"] + " · " + the_cat["department"],
                               orientation="h", marker_color="#2563EB"))
        fig.update_xaxes(title_text="net sales ($)", tickprefix="$", tickformat="~s")
        components.chart(fig, height=420, title="Category performance (top 15 by net sales)")
    with col2:
        dept_view = dept_all[dept_all["department"].isin(sel_dept)] if sel_dept else dept_all
        fig = px.pie(dept_view, names="department", values="net_sales", hole=0.55)
        components.chart(fig, height=420, title="Net sales share by department")

    col3, col4 = st.columns(2, gap="large")
    with col3:
        fig = px.scatter(cat, x="net_sales", y="gross_margin_pct", size="net_units",
                         color="department", hover_name="category",
                         labels={"net_sales": "net sales ($)",
                                 "gross_margin_pct": "gross margin %"})
        fig.update_xaxes(tickprefix="$", tickformat="~s")
        fig.update_yaxes(ticksuffix="%")
        components.chart(fig, height=340, title="Margin vs revenue by category")
    with col4:
        rc = cat.sort_values("return_rate", ascending=False).head(15)
        fig = go.Figure(go.Bar(x=rc["return_rate"] * 100,
                               y=rc["category"] + " · " + rc["department"],
                               orientation="h", marker_color="#F59E0B"))
        fig.update_xaxes(title_text="return rate %", ticksuffix="%")
        components.chart(fig, height=340, title="Highest return rates by category")

    components.section("Top products", "Filtered by the selected department and category.")
    products = database.query(*queries.top_products(200))
    if sel_dept:
        products = products[products["department"].isin(sel_dept)]
    if sel_cat:
        products = products[products["category"].isin(sel_cat)]
    top = products.head(25).copy()
    top["net_sales"] = top["net_sales"].map(lambda v: formatting.money(v))
    top["return_rate"] = top["return_rate"].map(lambda v: formatting.percent_fraction(v))
    top["gross_margin_pct"] = top["gross_margin_pct"].map(lambda v: formatting.percent_value(v))
    components.table(top.rename(columns={
        "product_name": "Product", "category": "Category", "department": "Department",
        "net_sales": "Net sales", "net_units": "Units",
        "gross_margin_pct": "Margin %", "return_rate": "Return rate",
    }), height=420)
    components.insight(
        "Margin is computed only where inventory cost is available (see docs/ANALYTICS_METHODOLOGY.md). "
        "Returns are reported separately and are not netted into the unit counts above."
    )