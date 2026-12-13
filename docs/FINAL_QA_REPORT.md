# Final Dashboard QA Report

**Scope:** pre-release quality audit of the Streamlit dashboard. No new features
were added. No analytics calculations, model parameters, churn labels, raw data or
model artifacts were changed — only dashboard presentation and one filter-wiring fix.

**Method:** inspected all eight pages; verified every KPI against DuckDB and the
generated reports; formatted-metric review; chart/filter/disclaimer/PII review;
full test suite; Streamlit `AppTest` smoke test and a real server boot.

---

## 1. Pages inspected

| Page | KPIs shown | Primary source | Filters |
|---|---|---|---|
| Executive Overview | gross/net revenue, customers, purchasers, orders, AOV, repeat rate | `monthly_revenue`, `customer_analytics`, `customer_rfm`, `category_analytics` | none |
| Revenue Analytics | gross, returns, cancelled, net, orders, AOV, return rate | `monthly_revenue`, `category_analytics` | month range |
| Customer Intelligence | purchasers, repeat rate, avg value, avg frequency, avg recency, AOV | `customer_rfm`, `customer_analytics` | RFM segments |
| Retention & Cohorts | cohorts, month-1/3 retention, avg cohort size, repeat rate | `cohort_retention`, `customer_acquisition_monthly` | months shown |
| Product Analytics | products, net sales, units, gross margin, avg margin, avg return | `product_analytics`, `category_analytics` | department, category |
| Geography & Acquisition | countries, top market (+share), top channel | `geographic_analytics`, `traffic_source_analytics` | country, channel |
| Churn Model Lab | ROC-AUC, PR-AUC(active), balanced acc, threshold, Brier | `models/churn_model_metadata.json`, `reports/*.md`, `churn_training_features` | none |
| Data Quality & Method | date range, source rows, table counts, validation pass/warn/fail | source + analytics tables, `docs/*` | none |

## 2. KPI verification against DuckDB

Every KPI was computed two ways — via the dashboard query builder and via an
independent SQL statement — and compared. **32 / 32 checks passed.**

| KPI | Verified value | KPI | Verified value |
|---|---:|---|---:|
| Gross revenue | $9,224,643.45 | Return rate (revenue) | 11.90% |
| Net revenue | $8,127,336.71 | Avg monetary (customer) | $112.69 |
| Total customers | 100,000 | Avg frequency | 1.48 |
| Purchasing customers | 72,123 | Avg recency | 394.3 days |
| Qualifying orders | 106,617 | Cohorts | 61 |
| Average order value | $76.23 | Month-1 retention | 2.87% |
| Repeat purchase rate | 33.72% | Month-3 retention | 2.55% |
| Returned value | $1,097,306.74 | Avg cohort size | 1,182 |
| Cancelled value | $1,602,475.45 | Products with sales | 29,046 |
| Gross margin (products) | $4,217,376.38 | Countries | 16 |
| Source rows | 926,820 | Top market / channel | China / Search |

Churn metrics reconciled to `reports/HOLDOUT_RESULTS.md` (see §4).

## 3. Metric formatting — fixed

**Problem:** churn scores were rendered with `formatting.ratio()`, which appended an
`"x"` suffix (`f"{v:.3f}x"`) and rounded to 3 decimals. ROC-AUC, PR-AUC, balanced
accuracy and Brier are **scores, not multipliers**, so the suffix was wrong.

**Fix:** added `formatting.decimal(value, decimals=3)` (plain decimal, no suffix)
and removed the misleading `ratio()` helper. Applied to the Churn page KPIs and the
model-card validation ROC-AUC, and to the Customer page average frequency.

Rendered values now:

| Metric | Displayed | Source (report) |
|---|---|---|
| Holdout ROC-AUC | **0.659** | 0.6587 (operating row) |
| PR-AUC active | **0.184** | 0.1836 |
| Balanced accuracy | **0.581** | 0.5808 |
| Brier score | **0.104** | 0.1036 |
| Avg order frequency | 1.48 | 1.478 |

No `x` suffix appears anywhere in the dashboard.

## 4. Churn Model Lab vs HOLDOUT_RESULTS.md — investigation

**Reported symptom:** the page number did not match the holdout report.

**Root cause (two compounding issues):**

1. **Formatter.** `formatting.ratio()` rendered the value as e.g. `0.659x`, not the
   plain decimal shown in the report.
2. **Which row / rounding.** The page reads the **operating-threshold row**
   (ROC-AUC `0.6587`), while a screenshot comparison is naturally made against the
   report's other row (raw cut, `0.6595`) or against the 4-decimal values. The page
   also rounded to 3 decimals while the report prints 4.

**Resolution:** plain 3-decimal decimals. Both report rows now display identically at
3 dp (`0.659`), so the page and `reports/HOLDOUT_RESULTS.md` agree. The page continues
to use the operating-threshold row, which is the correct operating point.

| Metric | Report (operating) | Page (before) | Page (after) |
|---|---|---|---|
| ROC-AUC | 0.6587 | `0.659x` | 0.659 |
| PR-AUC(active) | 0.1836 | `0.184x` | 0.184 |
| Balanced accuracy | 0.5808 | `0.581x` | 0.581 |
| Brier | 0.1036 | `0.104x` | 0.104 |

## 5. USD formatting

- All monetary KPIs use `$` with thousands separators (e.g. `$8,127,336.71`) or a
  compact `$` form (`$9.22M`).
- All money chart axes carry `tickprefix="$"` (and `tickformat="~s"` where compact),
  with axis titles such as *“net sales ($)”*.
- **Fixed:** the margin-vs-revenue scatter x-axis was missing the currency prefix;
  `tickprefix="$"` added.
- Percentages use `%` (fractions ×100; `retention_pct` is already 0–100).
- Every page states the data is synthetic and USD-denominated.

## 6. Charts — labels, legends, tooltips, axes

- **Titles:** every chart has an explicit title (verified across all pages).
- **Axes:** all money axes are currency-formatted; percentage axes use `ticksuffix="%"`
  (MoM growth, retention, return rate, repeat rate); counts use “customers”/“orders”.
- **Legends:** multi-series charts (gross vs net; new vs returning; returns vs
  cancelled) all show a legend.
- **Tooltips:** use Plotly defaults (series name + values) with a styled hover label;
  the cohort heatmap uses an explicit percent `hovertemplate`. Money values on hover
  reflect the currency-formatted axis. No misleading tooltips found.

## 7. Filter behaviour

| Filter | Affects |
|---|---|
| Revenue — month range | KPIs, gross/net bars, returns/cancellations, AOV trend, MoM growth |
| Customers — RFM segments | segment chart + segment profile table |
| Retention — months shown | heatmap, retention curve (and cohort window) |
| Products — department | category bar, scatter, return-rate bar, top-products table, **department donut (fixed)** |
| Products — category | category bar, scatter, return-rate bar, top-products table |
| Geography — country | revenue-by-country, customers-by-country |
| Geography — channel | channel revenue, repeat-rate-by-channel |

**Fix:** the department donut previously ignored the department filter; it now
respects it. Lifetime tables (category performance, acquisition trend) are
intentionally not date-filtered and are labelled as such.

## 8. Synthetic-data disclaimer

A global sidebar caption — **“Synthetic data · theLook eCommerce · USD”** — is present
on **every page** (verified via `AppTest`), and the Overview, Geography, Retention,
Churn and Data-Quality pages carry additional in-page synthetic-data notes.

## 9. Individual customer data

No page selects or displays individual-customer fields. A repository-wide grep of
`src/ci/dashboard/` for `user_id`, `email`, `first_name`, `last_name`,
`street_address`, `customer_name` returned **no matches**. All views are aggregates of
the analytics tables; no per-customer rows, contact details or addresses are exposed.

## 10. Tests

- `python -m pytest` → **138 passed** (unchanged count; the formatting change removed
  an unused helper and did not break any test).
- `AppTest` smoke test → **all 8 pages render with no exceptions**.
- Real server boot → **HTTP 200** (`streamlit run app.py --server.headless true`).

## 11. Data & model integrity

- No changes to analytics SQL/calculations, model parameters, churn labels, the
  `models/` artifact, or raw/Parquet data.
- The dashboard uses a single **read-only** DuckDB connection and never writes;
  source tables were verified unchanged after querying.
- The pipeline was not re-run in this QA pass; analytics tables and the model
  artifact retain their verified contents.

## 12. Changes made in this QA pass (presentation only)

| File | Change |
|---|---|
| `src/ci/dashboard/formatting.py` | added `decimal()`; removed the `"x"`-suffixing `ratio()` |
| `src/ci/dashboard/pages/churn.py` | ROC-AUC / PR-AUC / balanced-acc / Brier now plain decimals |
| `src/ci/dashboard/pages/customers.py` | average order frequency shown as a plain decimal |
| `src/ci/dashboard/pages/products.py` | department donut respects the department filter; scatter x-axis currency prefix |
| `docs/FINAL_QA_REPORT.md` | this report |

## Remaining notes / known limitations

- The churn model remains intentionally labelled **experimental and weak**; the page
  keeps the prominent warning and prevalence-baseline explanation.
- Country spellings (e.g. `España` / `Spain`) remain unmerged by design.
- The Churn page reads static reports; re-run `python -m ci.ml.train` to refresh them.
- Chart tooltips use Plotly defaults (values shown per series); no custom currency
  hover templates were added, to avoid unnecessary churn.