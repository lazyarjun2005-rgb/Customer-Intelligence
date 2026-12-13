# Customer Intelligence

An end-to-end **customer analytics and churn-intelligence platform** built on the
**theLook eCommerce** dataset — a local, reproducible stack of **DuckDB + Pandas +
scikit-learn + Streamlit + Plotly**.

It turns ~927K source records into a validated warehouse, a documented analytics
layer, a leakage-safe temporal churn dataset, an **honestly evaluated** (and weak)
churn model, and an 8-page interactive BI dashboard.

> **Dataset disclosure:** theLook is a *fictitious, fully synthetic* e-commerce
> dataset developed by the Looker team and distributed as a Google BigQuery public
> dataset. All values are illustrative, denominated in **USD**, and do **not**
> describe real people or transactions. See [`docs/LICENSING_REVIEW.md`](docs/LICENSING_REVIEW.md).

---

## Problem statement

E-commerce teams routinely ask: *who are our most valuable customers, are we
retaining them, where does revenue come from, and which customers are likely to
disengage?* Answering that well requires a reproducible data pipeline, trustworthy
analytics, careful time-aware machine learning, and a stakeholder-facing interface.

This project builds that full chain on a realistic-but-synthetic dataset, with a
deliberate emphasis on **methodological honesty**: leakage-safe labelling, chronological
validation, and reporting a weak model as weak rather than overstating it.

## What it does

- **Data foundation** — hash-verified ingestion of raw CSVs, typed Parquet, a DuckDB
  warehouse, and a data-quality validation battery.
- **Analytics** — RFM segmentation, cohort retention, monthly revenue (gross / returns
  / cancellations / net), product & category margin, geographic and acquisition views.
- **Machine learning** — a temporal churn dataset (180-day features → 90-day inactivity
  label) with observation/label windows, an embargo, and a chronological train/holdout
  split; baseline models, calibration and permutation explainability.
- **Dashboard** — an enterprise-style Streamlit app: dark navy sidebar, light workspace,
  eight pages, page-scoped filters.

---

## Technology stack

| Layer | Tools |
|---|---|
| Data ingestion | Python (`urllib`), SHA-256 + git-blob integrity checks |
| Storage / warehouse | DuckDB, Parquet (PyArrow) |
| Analytics | SQL (CTEs, window functions), Pandas, NumPy |
| Machine learning | scikit-learn (LogisticRegression, RandomForest, HistGradientBoosting), isotonic calibration |
| Dashboard | Streamlit, Plotly |
| Testing / QA | pytest, Streamlit `AppTest` |

Pinned versions: Python 3.14 · DuckDB 1.5.6 · pandas 3.1.2 · NumPy 2.5.5 · PyArrow 26.0.1 ·
scikit-learn 1.10.0 · Streamlit 1.68.0 · Plotly 7.2.0 (see `requirements.txt`).

---

## Architecture

```
GitHub CSV mirror (hash-verified)
        │  ci.data.ingestion      git-blob + SHA-256 verification
        ▼
data/raw/thelook/*.csv  (immutable, gitignored)
        │  ci.data.warehouse      typed CSV -> Parquet -> DuckDB
        ▼
warehouse/ecommerce.duckdb        (analytics store, gitignored)
        │  ci.data.validation     data-quality battery
        │  ci.analytics.*         RFM, cohorts, revenue, products, customers
        ▼
churn_training_features           (180d features → 90d inactivity label)
        │  ci.ml.train            baselines → time-ordered selection → calibration
        ▼
models/ (gitignored) · reports/*.md
        │  ci.dashboard / app.py  Streamlit + Plotly
        ▼
8-page interactive dashboard
```

---

## Dataset provenance

| | |
|---|---|
| Dataset | theLook eCommerce (`bigquery-public-data.thelook_ecommerce`) |
| Nature | **Fictitious / fully synthetic** (built by the Looker team) |
| Local source | GitHub CSV mirror `marcelFRO/ecommerce-analytics` (`data/raw/`) |
| Integrity | Every file verified against its git blob SHA-1 + SHA-256 (`data/manifest.json`) |
| Tables | `users`, `orders`, `order_items`, `products`, `inventory_items`, `distribution_centers` |
| Coverage | 2019-01-06 → 2024-01-17 · 926,820 rows |
| Licence | **No formal licence** — used locally for testing/evaluation only, **not redistributed** |

The raw files, Parquet, warehouse and model artifacts are **kept out of Git** and never
uploaded. See [`docs/DATA_DICTIONARY.md`](docs/DATA_DICTIONARY.md) and
[`docs/LICENSING_REVIEW.md`](docs/LICENSING_REVIEW.md).

---

## Analytics features

- **RFM segmentation** — recency/frequency/monetary quintiles + documented business
  segment labels (Champions, Loyal, At Risk, Hibernating, Lost, …).
- **Cohort retention** — acquisition-month cohorts and a month-by-month retention matrix
  (month 0 = 100% by construction).
- **Revenue** — monthly gross sales, returned value, cancelled value and net sales with
  month-over-month growth; returns and cancellations kept distinct.
- **Products** — product/category/department net sales, units, gross margin (where
  inventory cost is available) and return rates.
- **Customers** — purchase-frequency distribution, spend deciles, tenure/recency, and
  new-vs-returning acquisition.
- **Geography & channels** — revenue/customers by country and traffic source
  (country variants preserved, not merged).

---

## Machine learning methodology & honest evaluation

- **Target** — `future_90d_inactive`: no qualifying purchase in the 90 days after a
  cutoff. It is an **inactivity proxy**, not verified permanent churn.
- **Design** — 180-day observation window (features only ≤ cutoff), 90-day label window,
  eligibility (≥1 recent purchase), monthly cutoffs, a 90-day embargo, and a strictly
  chronological train / holdout split. No random split; identifiers excluded.
- **Models** — Dummy, Logistic Regression, Random Forest, HistGradientBoosting; selected
  by time-ordered validation ROC-AUC; isotonic calibration on validation only.
- **Result (honest)** — the positive (inactive) class is the **majority (~92%)**, so
  accuracy and inactive-class PR-AUC are misleading. The model is a **weak
  discriminator**: validation ROC-AUC ≈ 0.60, holdout ROC-AUC ≈ 0.66, minority-class
  PR-AUC ≈ 0.19 vs 0.12 baseline. The dominant signal (`tenure_days`) is a synthetic
  artefact. **It is not production-ready and not validated for real customer decisions.**
  Full evidence in `reports/HOLDOUT_RESULTS.md` and [`docs/CHURN_LABEL_DEFINITION.md`](docs/CHURN_LABEL_DEFINITION.md).

---

## Dashboard

Eight pages: **Executive Overview**, **Revenue Analytics**, **Customer Intelligence**,
**Retention & Cohorts**, **Product Analytics**, **Geography & Acquisition**,
**Churn Model Lab**, **Data Quality & Method**. See
[`docs/DASHBOARD_GUIDE.md`](docs/DASHBOARD_GUIDE.md).

### Screenshots

Screenshots are **not** embedded here yet (no fabricated images). Recommended captures
and the folder to place them are listed in
[`docs/SCREENSHOT_GUIDE.md`](docs/SCREENSHOT_GUIDE.md):

| Page | Suggested file |
|---|---|
| Executive Overview | `docs/screenshots/01-overview.png` |
| Revenue Analytics | `docs/screenshots/02-revenue.png` |
| Customer Intelligence | `docs/screenshots/03-customers.png` |
| Retention & Cohorts | `docs/screenshots/04-retention.png` |
| Product Analytics | `docs/screenshots/05-products.png` |
| Churn Model Lab | `docs/screenshots/06-churn.png` |
| Data Quality & Method | `docs/screenshots/07-data-quality.png` |

---

## Local installation

```bash
# 1) isolated environment (Python 3.14; DuckDB pinned to 1.5.6 for older CPUs)
uv venv .venv
uv pip install -r requirements.txt
uv pip install -e .          # optional: makes `import ci` available everywhere

# 2) build the data foundation + analytics
python -m ci.pipeline

# 3) train + evaluate the churn model (writes reports/ and models/)
python -m ci.ml.train
```

> DuckDB **2.0.x** wheels require AVX2 and can crash with "Illegal instruction" on older
> x86 CPUs. 1.5.6 is pinned for compatibility.

## Launch instructions

```bash
streamlit run app.py         # or: .venv/bin/streamlit run app.py
```

Opens the dashboard (default `http://localhost:8501`). The app reads the existing
warehouse and model card read-only; it never retrains or rewrites data.

## Testing instructions

```bash
python -m pytest             # data + analytics + churn-leakage + ML + dashboard tests
```

Includes a Streamlit `AppTest` smoke test that renders every page and asserts no errors.

---

## Project structure

```
app.py                      Streamlit entry point
src/ci/
  data/       ingestion · validation · warehouse (DuckDB)
  analytics/  rfm · cohorts · revenue · products · customers · temporal · sql/
  ml/         dataset · preprocessing · evaluate · train · explain
  dashboard/  config · database · queries · formatting · styles · components · pages/
tests/  docs/  reports/
models/ (gitignored)   data/ (raw/parquet gitignored)
```

---

## Documentation

- `docs/ANALYTICS_METHODOLOGY.md` · `docs/CHURN_LABEL_DEFINITION.md` · `docs/FEATURE_DICTIONARY.md`
- `docs/DATA_DICTIONARY.md` · `docs/MODEL_DATA_AUDIT.md` · `docs/DASHBOARD_GUIDE.md`
- `docs/PROJECT_OVERVIEW.md` · `docs/FINAL_QA_REPORT.md` · `docs/LICENSING_REVIEW.md`
- `docs/SCREENSHOT_GUIDE.md` · `docs/REPRODUCIBILITY.md`
- `docs/PUBLIC_RELEASE_MANIFEST.md` · `docs/PUBLIC_RELEASE_CHECKLIST.md`
- `reports/` — model evaluation, feature importance, holdout results

---

## Limitations

- **Synthetic data** — all values are illustrative; absolute dollar figures are not real.
- **Churn model is weak** — an experimental inactivity proxy; not for production use.
- **Structural single-purchase behaviour** — ~66% of buyers purchase once (max 4 orders).
- **No `events` table** in the local mirror — web-behaviour analysis is out of scope.
- **Known data artefacts** — timestamp inversions in `order_items`; country encoding
  variants (e.g. `España`/`Spain`) preserved rather than merged.
- **No project licence yet** — review `docs/LICENSING_REVIEW.md` before reuse or redistribution.

---

## Attribution & licensing notice

This is an independent, substantially rewritten implementation, **inspired by / started
from** the **CustomerLens** starter repository by **Pratham Khare and Ansh**. That starter
repository publishes **no LICENSE** (all rights reserved), so **none of its files are
included in this release** — the legacy script (`ml/churn_segmentation.py`) and the
starter README/requirements were deliberately **excluded**. Attribution is given here as
a courtesy; the upstream project is not redistributed.

**No project-wide licence has been added.** The theLook dataset also has **no formal
licence** and is **not redistributed** (raw data, warehouse and model binaries are
gitignored and regenerated locally). See
[`docs/LICENSING_REVIEW.md`](docs/LICENSING_REVIEW.md) before choosing a licence for this
code.

The dataset is used locally for evaluation only, is **never redistributed**, and is kept
out of Git (`data/raw/`, `data/parquet/`, `warehouse/`, `models/` are gitignored).