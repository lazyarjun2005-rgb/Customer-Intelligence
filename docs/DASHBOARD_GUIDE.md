# Dashboard Guide — Customer Intelligence

An interactive Business Intelligence application built with **Streamlit + DuckDB +
Plotly**. It reads the existing analytics tables and the existing churn model card;
it does **not** rebuild the warehouse, recompute analytics, or retrain the model.

## Launch

From the repository root:

```bash
streamlit run app.py
```

The app uses the project virtualenv. If Streamlit is not on your PATH:

```bash
.venv/bin/streamlit run app.py
```

Then open the local URL Streamlit prints (default `http://localhost:8501`).

## Design

- **Dark navy sidebar** for navigation and filters; **light workspace** for content.
- Restrained enterprise palette (one accent blue, neutral greys), subtle borders,
  consistent KPI cards and chart styling.
- All monetary values are **USD** and come from a **synthetic** dataset
  (theLook eCommerce). They are illustrative, not real.

## Pages

| # | Page | What it shows | Primary tables |
|---|------|---------------|----------------|
| 1 | **Executive Overview** | Gross/net revenue, customers, orders, AOV, repeat rate; revenue and acquisition trends; RFM and category mix; data-driven summary | `monthly_revenue`, `customer_analytics`, `customer_rfm`, `category_analytics` |
| 2 | **Revenue Analytics** | Gross, returns, cancellations, net; AOV and MoM growth; revenue by category. **Month-range filter** | `monthly_revenue`, `category_analytics` |
| 3 | **Customer Intelligence** | RFM segments, frequency and recency distributions, spend deciles, segment profiles. **Segment filter** | `customer_rfm`, `customer_analytics` |
| 4 | **Retention & Cohorts** | Cohort heatmap (month 0 = 100%), retention curve, cohort sizes, orders-per-customer. **Months-shown filter** | `cohort_retention`, `customer_acquisition_monthly` |
| 5 | **Product Analytics** | Category/department performance, margin-vs-revenue, return rates, top products. **Department + category filters** | `product_analytics`, `category_analytics` |
| 6 | **Geography & Acquisition** | Revenue and customers by country, channel revenue and repeat rate, acquisition trend. **Country + channel filters** | `geographic_analytics`, `traffic_source_analytics` |
| 7 | **Churn Model Lab** | Model card, temporal splits, candidate comparison, holdout metrics, confusion matrix, calibration, permutation importance, limitations | `churn_training_features`, model card + reports |
| 8 | **Data Quality & Method** | Provenance, date range, row counts, validation findings, churn-label and feature definitions, known limitations | `docs/*`, source + analytics tables |

## Interactivity & filters

Filters are **page-scoped** and only appear where they affect a visualisation:

- Revenue: month range (affects the trend, KPIs, AOV and growth charts).
- Customers: RFM segment multiselect (affects the segment chart and profiles).
- Retention: months-shown slider (heatmap and curve).
- Products: department and category multiselect.
- Geography: country and traffic-source multiselect.

A **Refresh data** button in the sidebar clears the query cache (useful after
re-running the pipeline). Filters use Streamlit widget state only; no custom
session-state juggling.

## Data integrity

- The dashboard opens **one read-only DuckDB connection** and never writes.
- No raw fact tables are loaded into pandas; pages run aggregated SQL.
- Revenue is never multiplied through joins — the category/product/monthly
  tables already reconcile to the same net total.
- **Country values are preserved exactly** (e.g. `España` vs `Spain` are not merged).
- Returned and cancelled values are kept distinct; no refund amounts are invented.

## Churn page — honesty

The model is an **experimental 90-day inactivity proxy** with **weak performance**.
The page shows this warning prominently and:

- distinguishes **inactive = positive (majority)** from **active = negative (minority)**;
- shows prevalence baselines and explains why the ~0.93 inactive PR-AUC is misleading;
- reports ROC-AUC, PR-AUC(both classes), balanced accuracy, precision/recall,
  F1 macro, Brier, calibration and the confusion matrix;
- uses **permutation importance** (SHAP was not used — no Python 3.14 wheel);
- embeds the full generated reports.

Probabilities are **not** presented as reliable business predictions.

## Performance

- DuckDB SQL aggregation only; aggregated results are small.
- `@st.cache_resource` reuses the read-only connection; `@st.cache_data` caches
  query results; a lock serialises access to the shared connection.
- Charts are limited to aggregated series (e.g. top 15–25 rows), never raw rows.
- Peak memory for the whole app is modest and well within 8 GB.

## Tests

```bash
.venv/bin/python -m pytest          # includes dashboard query, filter, artifact and smoke tests
```

The smoke test (`tests/test_dashboard_app.py`) uses Streamlit's `AppTest` to render
every page and assert no exceptions.

## Files

```
app.py
.streamlit/config.toml
src/ci/dashboard/
  config.py  database.py  queries.py  formatting.py  styles.py  components.py
  pages/  overview, revenue, customers, retention, products, geography, churn, quality
```

## Troubleshooting

- **"Model card not found"** on the Churn page → run `python -m ci.ml.train` once.
- **Empty charts** → confirm the warehouse exists (`warehouse/ecommerce.duckdb`)
  and analytics tables are built (`python -m ci.analytics.build`).
- **Port 8501 in use** → `streamlit run app.py --server.port 8502`.