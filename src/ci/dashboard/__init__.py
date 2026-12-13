"""Customer Intelligence Streamlit dashboard.

Modules
-------
config      pages, palette, copy, segment descriptions
database    read-only DuckDB connection + cached query helpers
queries     all SQL (returns (sql, params)) and artifact loaders
formatting  currency / percent / number helpers
styles      CSS injection + Plotly theme
components  reusable KPI cards, headers, charts, tables
pages/*     one render() per dashboard page
"""