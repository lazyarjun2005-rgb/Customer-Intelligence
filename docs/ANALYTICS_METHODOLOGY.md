# Analytics Methodology

This document defines every analytical metric produced by the analytics layer,
the SQL assumptions behind it, and the known limitations of the data. All
figures quoted as "measured" come from the current `warehouse/ecommerce.duckdb`
and are reproducible with `python -m ci.analytics.build`.

Source data: **theLook eCommerce**, a *fictitious / synthetic* dataset developed
by the Looker team and distributed as a Google BigQuery public dataset. No real
people or transactions. See `docs/DATA_DICTIONARY.md` and `docs/manifest` notes.

---

## 1. Common definitions (used everywhere)

| term | definition | rationale |
|---|---|---|
| **qualifying order** | `orders.status <> 'Cancelled'` | a cancelled order was never completed; it is excluded from activity, recency, frequency, cohorts and churn |
| **gross sales** | `SUM(order_items.sale_price)` over items in qualifying orders (includes items later **Returned**) | gross value before returns |
| **returned value** | `SUM(order_items.sale_price)` where item `status = 'Returned'` | the returned item's sale price is used as the reversal value; **there is no refund-amount field**, so this is a documented proxy, not an invented refund |
| **cancelled value** | `SUM(order_items.sale_price)` where item `status = 'Cancelled'` | never-realised value; excluded from gross and net |
| **net sales** | gross sales − returned value | realised revenue |
| **`ANALYSIS_DATE`** | derived at build time as *day after the latest observed timestamp* → **2024-01-22** | never hard-coded; keeps recency/tenure stable |
| **month basis** | `orders.created_at` (the canonical order date) | `order_items.created_at` has synthetic inversions and is not used for month bucketing |
| **active customer** | customer with ≥1 qualifying order in the period | |

**Status semantics verified in the warehouse:** `orders.status` and
`order_items.status` agree for every joined row (`Complete`, `Shipped`,
`Processing`, `Cancelled`, `Returned`), and `returned_at` is set **only** when
status = `Returned`. There is therefore no ambiguity about what a "return" is.

**Distinguishing returns and cancellations is preserved** in every revenue table:
`gross_sales`, `returned_value`, `cancelled_value` and `net_sales` are separate
columns. No refund amount is inferred.

---

## 2. RFM analysis — `customer_rfm`

One row per **user** (100,000), including non-purchasers.

| field | definition |
|---|---|
| `recency_days` | `ANALYSIS_DATE − last qualifying purchase date` (NULL if never purchased) |
| `frequency` | count of qualifying orders, lifetime |
| `first_purchase_date` / `last_purchase_date` | first / last qualifying purchase |
| `tenure_days` | `ANALYSIS_DATE − users.created_at` (account age) |
| `days_since_first_purchase` | `ANALYSIS_DATE − first purchase` |
| `gross_value` | gross sales (includes returned items) |
| `returned_value` | value of returned items |
| `monetary` | **net** value = `gross_value − returned_value` |
| `avg_order_value` | `monetary / frequency` |
| `return_rate` | `returned_items / total_items` |
| `r_score`, `f_score`, `m_score` | `NTILE(5)` **among purchasers only**; 5 = best |
| `segment_label` | rule-based label (below) |

### Scoring
- `r_score` = 5 for smallest `recency_days` (most recent), 1 for largest.
- `f_score` = 5 for largest `frequency`.
- `m_score` = 5 for largest `monetary`.
- Scores are computed with `PARTITION BY is_purchaser`, so non-purchasers do not
  distort the quintiles. Non-purchasers get NULL scores and label
  `Never Purchased`.

### Segment rules (evaluated top-to-bottom; first match wins)
| order | segment | condition |
|---:|---|---|
| 1 | Champions | R≥4, F≥4, M≥4 |
| 2 | Loyal Customers | R≥3, F≥3, M≥3 |
| 3 | Cant Lose Them | R≤2, F≥4, M≥4 |
| 4 | Potential Loyalists | R≥4, F≥3 |
| 5 | New Customers | R≥4, F=1 |
| 6 | Promising | R≥3, F≤2 |
| 7 | Lost | R=1, F≤2 |
| 8 | At Risk | R≤2, F≥4 |
| 9 | Hibernating | R≤2, F≤2 |
| 10 | Need Attention | everything else |
| — | Never Purchased | no qualifying order |

> These are **documented business rules**, not cluster outputs and not ground
> truth. They are deterministic and auditable. A separate unsupervised
> segmentation (e.g. K-Means) is out of scope and must not be presented as if it
> were the same thing.

**Measured (purchasers = 72,123; never purchased = 27,877):**

| segment | customers | share |
|---|---:|---:|
| Loyal Customers | 11,748 | 16.29% |
| Lost | 9,958 | 13.81% |
| Need Attention | 9,897 | 13.72% |
| Promising | 9,555 | 13.25% |
| Champions | 9,486 | 13.15% |
| Hibernating | 5,872 | 8.14% |
| Potential Loyalists | 5,483 | 7.60% |
| Cant Lose Them | 4,387 | 6.08% |
| New Customers | 3,465 | 4.80% |
| At Risk | 2,272 | 3.15% |

Average purchaser: recency ≈ 394 days, frequency ≈ 1.48 orders, monetary ≈ $112.69.
**Maximum qualifying orders per customer in this dataset is 4** — a structural
limit of the synthetic data (see §9).

---

## 3. Cohort retention — `cohort_retention`

- **cohort_month** = month of the customer's first qualifying purchase.
- **activity_month** = any month with a qualifying purchase.
- **month_offset** = whole months between cohort and activity month.
- **retention_pct** = active customers at offset / cohort size × 100.
- Offset 0 is therefore 100% by construction (verified: min = max = 100 across all
  61 cohorts).

Measured: 61 acquisition cohorts (2019-01 … 2024-01), 1,737 cohort×offset rows.
Cohort month and activity month use the **same** qualifying-order definition and
the **same** date basis, so the matrix is internally consistent.

---

## 4. Revenue — `monthly_revenue`

One row per calendar month (61 months). Columns: `orders`, `active_customers`,
`gross_sales`, `returned_value`, `cancelled_value`, `net_sales`,
`avg_order_value`, `revenue_growth_pct` (month-over-month on net sales).

Measured totals: gross **$9,224,643.45**, returned **$1,097,306.74**, cancelled
**$1,602,475.45**, net **$8,127,336.71**, qualifying orders **106,617**.

**Reconciliation invariant (tested):** `Σ monthly_revenue.net_sales` =
`Σ product_analytics.net_sales` = `Σ category_analytics.net_sales`. This proves
the fact table is not multiplied anywhere.

---

## 5. Product & category analytics

`product_analytics` (one row per product with sales; 29,046 of 29,120 products)
and `category_analytics` (one row per **category × department**; 36 rows).

Definitions: `gross_units` (non-cancelled items), `net_units` (non-cancelled,
non-returned), `returned_units`, `gross_sales`, `net_sales`, `cogs`
(`SUM(inventory_items.cost)` over net units), `gross_margin`,
`gross_margin_pct = margin / net_sales`, `return_rate = returned_units /
gross_units`.

**Join safety:** `order_items → orders` (many-to-one), `order_items → products`
(many-to-one), `order_items → inventory_items` (many-to-one on a primary key).
All revenue is computed from the `order_items` fact grain; **no pre-aggregated
table is re-joined**, so units and values are never double counted. The
category roll-up sums *measures* only and deliberately does **not** sum `orders`
(one order can contain several products of the same category).

Measured top categories by net sales: Outerwear & Coats (Men) $616,714;
Jeans (Men) $594,204; Suits & Sport Coats (Men) $497,930. Gross margins
≈ 46–60%; return rates ≈ 11–13%.

---

## 6. Customer analytics

- **`customer_analytics`** (per user): orders, net/gross value, AOV, tenure,
  recency, `monetary_decile` (NTILE(10) among purchasers; 10 = top spenders),
  `frequency_bucket` (`1`, `2`, `3-4`, `5+`). Measured frequency: 47,805 bought
  once, 16,789 twice, 7,529 three-or-four times; **no customer exceeds 4**.
- **`customer_acquisition_monthly`**: new vs returning customers per month.
- **`geographic_analytics`**: per country (16 countries). Top by net sales:
  China $2.79M, United States $1.83M, Brasil $1.16M.
- **`traffic_source_analytics`**: per acquisition source. Search dominates
  ($5.70M); repeat-purchase rate is nearly identical across all five sources
  (≈ 33–34%), a known property of this synthetic dataset.

Per-user revenue is aggregated to one row per user **before** joining to `users`,
so dimension joins never multiply facts.

---

## 7. SQL assumptions (summary)

1. Month bucketing uses `orders.created_at`, not `order_items.created_at`.
2. Cancelled ≠ Returned ≠ Complete: kept as distinct measures.
3. Returned value is proxied by `sale_price` (no refund field exists).
4. Orders with all items cancelled are still `status = 'Cancelled'` and excluded.
5. 7,921 users have **only** cancelled orders; they are non-purchasers
   (72,123 purchasers = 80,044 with any order − 7,921 cancelled-only).
6. Country values include encoding duplicates (e.g. `España`/`Spain`) and are
   **not** normalised in the pipeline (reported as-is: 16 distinct values).

---

## 8. Materialised tables

| table | grain | rows (measured) |
|---|---|---:|
| `customer_rfm` | user | 100,000 |
| `monthly_revenue` | month | 61 |
| `cohort_retention` | cohort × offset | 1,737 |
| `product_analytics` | product | 29,046 |
| `category_analytics` | category × department | 36 |
| `customer_analytics` | user | 100,000 |
| `customer_acquisition_monthly` | month | 61 |
| `geographic_analytics` | country | 16 |
| `traffic_source_analytics` | source | 5 |
| `churn_training_features` | customer × cutoff | 385,104 |
| `churn_cutoffs` | cutoff | 51 |
| `churn_dataset_metadata` | row | 1 |

---

## 9. Known limitations

1. **Synthetic data.** Distributions (e.g. max 4 orders/customer, identical
   traffic-source loyalty, front-loaded final month) are artefacts of the
   generator, not real customer behaviour. Absolute dollar values are not
   realistic; relative comparisons are the defensible signal.
2. **Inactivity ≠ churn.** The churn target is a 90-day inactivity proxy, not
   verified permanent churn. See `docs/CHURN_LABEL_DEFINITION.md`.
3. **Structural single-purchase behaviour.** ~66% of purchasers buy exactly once,
   so any inactivity target is dominated by "did not return" (base rate ≈ 92%).
4. **No refund amounts.** Returned value is the item's `sale_price`.
5. **Country encoding duplicates** are not normalised yet.
6. **Timestamp inversions** in `order_items` (shipped/delivered before created)
   are known data-generation artefacts; delivery-time analysis should use
   `orders`, not `order_items`.
7. **`events` table absent** (not available from the no-auth mirror); web
   behaviour is out of scope.