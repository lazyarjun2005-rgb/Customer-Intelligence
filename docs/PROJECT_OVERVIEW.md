# Project Overview — Customer Intelligence

A modular customer-analytics / churn platform on the **theLook eCommerce**
dataset (synthetic), built with **DuckDB + pandas + Parquet**, and presented through
a **Streamlit + Plotly** dashboard.

> The project started from a starter repository that described a much larger app than
> it contained. In this public release, all starter files are **excluded** (see
> `docs/PUBLIC_RELEASE_MANIFEST.md`); the implementation here is independently written.

## Pipeline

```
marcelFRO/ecommerce-analytics data/raw/*.csv         (pinned, hash-verified)
        │
        ▼  ci.data.ingestion      download + verify (git blob SHA-1) -> data/manifest.json
data/raw/thelook/*.csv              immutable source (gitignored)
        │
        ▼  ci.data.warehouse      typed CSV -> Parquet -> DuckDB
data/parquet/thelook/*.parquet      standardized columnar form (gitignored)
warehouse/ecommerce.duckdb          analytical store (gitignored)
        │
        ▼  ci.data.validation     data-quality battery
docs/data_quality_report.md         measured results
        │
        ▼  ci.analytics.*         RFM, revenue, cohorts, products, customers
warehouse/*.duckdb                  + leakage-safe temporal churn dataset
docs/ANALYTICS_METHODOLOGY.md · docs/CHURN_LABEL_DEFINITION.md · docs/FEATURE_DICTIONARY.md
```

Analytics outputs (materialised in DuckDB): `customer_rfm`, `monthly_revenue`,
`cohort_retention`, `product_analytics`, `category_analytics`,
`customer_analytics`, `customer_acquisition_monthly`, `geographic_analytics`,
`traffic_source_analytics`, `churn_training_features`, `churn_cutoffs`,
`churn_dataset_metadata`.

## Layout

| path | purpose |
|---|---|
| `src/ci/config.py` | paths, source definitions, constants |
| `src/ci/data/ingestion.py` | download + integrity verification |
| `src/ci/data/validation.py` | data-quality checks + report |
| `src/ci/data/warehouse.py` | Parquet + DuckDB build + schema doc |
| `src/ci/pipeline.py` | one-command runner |
| `src/ci/analytics/rfm.py` | RFM + segment labels |
| `src/ci/analytics/revenue.py` | monthly gross/returned/cancelled/net + growth |
| `src/ci/analytics/cohorts.py` | acquisition-cohort retention matrix |
| `src/ci/analytics/products.py` | product & category sales / margin / returns |
| `src/ci/analytics/customers.py` | customer summary, acquisition, geography, traffic |
| `src/ci/analytics/temporal.py` | leakage-safe temporal churn dataset |
| `src/ci/analytics/sql/` | versioned analytic SQL (001–006) |
| `src/ci/ml/dataset.py` | load churn features; fit/embargo/validation/holdout frames |
| `src/ci/ml/preprocessing.py` | impute + one-hot (+ optional scaling) ColumnTransformer |
| `src/ci/ml/evaluate.py` | imbalance-aware metrics, calibration, thresholds, lift |
| `src/ci/ml/train.py` | baselines, time-ordered selection, calibration, persistence |
| `src/ci/ml/explain.py` | permutation importance + local occlusion explanations |
| `models/` | trained model artifacts (Git-ignored) |
| `reports/` | evaluation, feature-importance and holdout reports |
| `app.py` | Streamlit entry point (dark sidebar / light workspace) |
| `src/ci/dashboard/` | config, database, queries, formatting, styles, components, pages/ |
| `src/ci/dashboard/pages/` | overview, revenue, customers, retention, products, geography, churn, quality |
| `tests/` | integrity, schema, PK/FK, analytics, churn-leakage, reproducibility |
| `docs/` | audit, schema, dictionary, quality, methodology, churn label, features |

## Run it

```bash
# environment (Python 3.14 works; duckdb pinned to 1.5.6 for this CPU)
uv venv .venv
uv pip install -r requirements.txt
uv pip install -e .            # optional: makes `import ci` available everywhere

# build everything (idempotent: ingestion reuses verified files)
.venv/bin/python -m ci.pipeline

# or individual steps
.venv/bin/python -m ci.data.ingestion
.venv/bin/python -m ci.data.warehouse
.venv/bin/python -m ci.data.validation
.venv/bin/python -m ci.analytics.build      # all analytics tables
.venv/bin/python -m ci.analytics.temporal   # churn dataset + leakage checks
.venv/bin/python -m ci.ml.train             # train + single holdout evaluation
.venv/bin/python -m ci.ml.train --no-holdout  # fit/validate only

# launch the dashboard
streamlit run app.py

# tests
.venv/bin/python -m pytest -q
```

## Licence / data handling

The dataset has **no formal licence**; the publisher states the synthetic contents
are provided for product discovery, testing and evaluation. It is used here
locally for that purpose only, is **never redistributed**, and is kept out of Git
(`.gitignore`). See `data/manifest.json` and `docs/DATA_DICTIONARY.md`.
