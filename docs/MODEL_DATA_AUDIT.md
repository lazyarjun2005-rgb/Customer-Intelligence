# Model Data Audit

**Purpose:** verify that `churn_training_features` is a sound, leakage-free basis
for modelling *before* any model is trained. Every figure below is measured from
`warehouse/ecommerce.duckdb`.

**Target:** `future_90d_inactive` — 1 if no qualifying purchase in
`(cutoff, cutoff+90d]`. This is a **90-day inactivity proxy**, not verified
permanent churn (see `docs/CHURN_LABEL_DEFINITION.md`).

---

## 1. Table and metadata

`churn_dataset_metadata` (measured):

| field | value |
|---|---|
| first_cutoff | 2019-08-01 |
| last_cutoff | 2023-10-01 |
| observation_days | 180 |
| label_days | 90 |
| embargo_days | 90 |
| holdout_start | 2023-05-01 |
| data_min_order_date | 2019-01-06 |
| data_max_order_date | 2024-01-17 |
| total_rows / train / embargo / holdout | 385,104 / 236,041 / 42,704 / 106,359 |

`churn_training_features`: **385,104 rows**, **57,523 unique customers**.

## 2. Feature columns, types, missingness

**20 model features** (contract: `ci.analytics.temporal.FEATURE_COLUMNS`):

- **Numeric (17):** `tenure_days`, `orders_180d`, `net_value_180d`, `items_180d`,
  `categories_180d`, `products_180d`, `returned_items_180d`, `return_rate_180d`,
  `recency_days`, `lifetime_orders`, `lifetime_net_value`, `lifetime_items`,
  `lifetime_categories`, `lifetime_products`, `days_since_first_purchase`,
  `avg_order_value`, `age`.
- **Categorical (3):** `gender`, `country`, `traffic_source`.
- **Missing values:** **0** across all 20 features.
- Types are coherent (counts are integers; values/rates are doubles).

## 3. Identifier exclusion (critical)

| check | result |
|---|---|
| `ID_COLUMNS` | `("user_id", "cutoff")` |
| ID ∩ feature overlap | **empty** |
| label in features | **False** |
| `future_orders_90d` (future-derived) in features | **False** |
| `split`, window-boundary columns in features | **False** |

Enforced in code by `dataset.to_frame()` (raises if any of `IDS`/`LABEL` appear
in `X`) and by the forbidden-feature set in `ci.ml.config`.

## 4. Duplicates and split composition

- **Duplicate `(user_id, cutoff)` rows: 0.**
- Customers per split: train **37,251**, embargo **18,528**, holdout **30,884**.
- Customer overlap train ∩ holdout: **10,612** — expected for panel data (the same
  customer appears at different cutoffs); it is **not** label leakage because
  holdout rows are never used in training.

| split | rows | customers | cutoffs | inactive rate |
|---|---:|---:|---:|---:|
| train | 236,041 | 37,251 | 42 | 93.42% |
| embargo | 42,704 | 18,528 | 3 | 90.75% |
| holdout | 106,359 | 30,884 | 6 | 88.09% |

## 5. The 91.65% positive label rate — investigation

Overall: **352,948 / 385,104 = 91.65%** positive (inactive).

**Is it a label-generation bug?** No evidence of one:

1. The label is recomputed independently on a ~1% sample in the analytics test
   suite and matches exactly (`tests/test_analytics_temporal.py`).
2. The label is a pure function of future orders: `no purchase in (cutoff,
   cutoff+90]`. Cancelled orders are the only exclusions.
3. The rate **declines smoothly over time** (2019 ≈ 95% → 2023-07 ≈ 88.6%) as the
   customer base accumulates repeat buyers — a coherent trend, not a random or
   corrupted assignment.

**Why it is so high (structural, not a bug):**

- **~66% of purchasers buy exactly once**, and **no customer exceeds 4 orders**
  (measured in the customer matrix). For a one-time buyer, "no purchase in the
  next 90 days" is almost always true.
- Churn rate by `orders_180d`: 1→0.920, 2→0.875, 3→0.869, 4→1.000 (tiny groups).
- Churn rate by `recency_days`: 0–30 → 0.907, 31–90 → 0.915, 91–180 → 0.923.

So the target is a **legitimate inactivity proxy dominated by structural
single-purchase behaviour**. It is heavily imbalanced and only weakly related to
observable history. This is the honest character of the synthetic theLook data.

## 6. Signal check (is there anything to learn?)

Univariate point-biserial correlation with the label (40k-row probe):

| feature | corr | feature | corr |
|---|---:|---|---:|
| `tenure_days` | **+0.095** | `lifetime_net_value` | −0.007 |
| `orders_180d` | −0.047 | `lifetime_items` | −0.005 |
| `recency_days` | +0.029 | `avg_order_value` | −0.000 |
| `days_since_first_purchase` | +0.028 | `return_rate_180d` | −0.000 |
| `net_value_180d` | −0.016 | `items_180d` | −0.017 |

Churn by tenure: `<1y 0.887`, `1–2y 0.926`, `2–3y 0.941`, `3y+ 0.951` — i.e. the
**strongest signal is "longer-tenured customers churn more"**, which is a
synthetic artefact (real firms usually see the opposite). All other
relationships are near zero.

A quick in-sample logistic probe (40k rows) reached ROC-AUC ≈ **0.614**,
PR-AUC(active) ≈ **0.127** (vs 0.085 prevalence). This sets a realistic
expectation: **a weak-but-beating-chance model is the honest ceiling.**

## 7. Chronological split and embargo (confirmed)

- **Holdout:** `split='holdout'` = 2023-05-01 … 2023-10-01 (6 cutoffs), untouched
  until the final evaluation.
- **Train:** `split='train'` = 2019-08-01 … 2023-01-01 (42 cutoffs).
- **Internal time-ordered validation** (within train):
  - fit: 2019-08-01 … 2022-07-01 (36 cutoffs, 165,963 rows, 94.02% inactive)
  - embargo: 2022-08-01 … 2022-09-01 (2 cutoffs)
  - validation: 2022-10-01 … 2023-01-01 (4 cutoffs, 48,782 rows, 91.78% inactive)
  - An **internal 90-day embargo** separates fit from validation so no fit label
    window reaches the validation features.
- The analytics-layer guarantee still holds: last train label window ends
  2023-04-01 < first holdout cutoff 2023-05-01.

## 8. Conclusion

- The dataset is **clean and leakage-safe** for modelling: no duplicates, no
  nulls, identifiers excluded, chronological splits verified.
- The label is **valid but heavily imbalanced (≈92%)** and only **weakly related**
  to the features; the dominant signal (`tenure_days`) is a synthetic artefact.
- Therefore: build the full baseline pipeline, but **expect modest discrimination**
  and report it honestly rather than optimising for accuracy. No target definition
  is changed.