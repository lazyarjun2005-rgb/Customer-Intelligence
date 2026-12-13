# Churn Label Definition & Temporal Design

This document defines the churn target, the temporal windows, the eligible
population, the chronological split, and the leakage controls for the
`churn_training_features` dataset.

> **This is an inactivity proxy, not verified permanent churn.** A customer who
> is "inactive" for 90 days may return later. The label is defined before
> modelling; this document and the dataset are the foundation for the separately
> evaluated churn model (see `reports/HOLDOUT_RESULTS.md`).

---

## 1. Target: `future_90d_inactive`

```
future_90d_inactive = 1  if the customer made NO qualifying purchase in (cutoff, cutoff + 90 days]
                      0  otherwise
```

"Qualifying purchase" = `orders.status <> 'Cancelled'` (identical to the rest of
the analytics layer; see `docs/ANALYTICS_METHODOLOGY.md` §1).

A **Returned** order still counts as activity (the customer did transact); a
**Cancelled** order does not. The label counts *orders placed*, not *revenue*.

---

## 2. Windows

```
          observation window (features)        label window (target)
   ───────────────────[ cutoff-180d , cutoff ]  ( cutoff , cutoff+90d ]
                              cutoff                 ↑                 ↑
                          (feature cutoff)      label starts      label ends
```

| window | length | used for |
|---|---|---|
| observation | 180 days ending **on** cutoff | all features |
| label | 90 days strictly after cutoff | target only |

Constants live in `src/ci/analytics/temporal.py`
(`OBS_DAYS=180`, `LABEL_DAYS=90`, `EMBARGO_DAYS=90`, `HOLDOUT_MONTHS=6`).

---

## 3. Eligibility

A customer enters the modelling population at a cutoff **only if** they have
**≥ 1 qualifying purchase in `[cutoff-180d, cutoff]`**. A customer with no recent
purchase is not "churn risk" — they are already inactive and out of scope for
this prediction. This rule is enforced in SQL (`obs` CTE) and tested.

Measured eligible population per monthly cutoff grows from **690** (2019-08) to
**20,272** (2023-10), reflecting the dataset's growth.

---

## 4. Cutoff derivation (data-driven, never hard-coded)

From the actual `orders` coverage `2019-01-06 … 2024-01-17`:

- **first cutoff** = first day of the first month ≥ `min(order_date) + 180d`
  → **2019-08-01**
- **last cutoff** = first day of the last month ≤ `max(order_date) − 90d`
  → **2023-10-01**
- cutoffs are **monthly**, yielding **51 rolling snapshots**
  (`generate_series(..., INTERVAL 1 MONTH)`).

This guarantees **both** windows are fully observed for every cutoff. Cutoffs
whose label window would run past the last order date are excluded
("incomplete future observation windows").

---

## 5. Chronological split (no random splitting)

| split | cutoffs | count | rows | churn rate |
|---|---|---:|---:|---:|
| **train** | 2019-08-01 … 2023-01-01 | 42 | 236,041 | 93.42% |
| **embargo** | 2023-02-01 … 2023-04-01 | 3 | 42,704 | 90.75% |
| **holdout** | 2023-05-01 … 2023-10-01 | 6 | 106,359 | 88.09% |

- `holdout_start = 2023-05-01` (= last cutoff − 5 months).
- The **embargo** is 90 days: cutoffs between `holdout_start − 90d` and
  `holdout_start` are tagged `embargo` and excluded from both train and holdout.
- **Chronological guarantee (tested):** the latest train label window ends
  `2023-04-01`, strictly **before** the first holdout cutoff `2023-05-01`.
  Therefore no training label is constructed from data that overlaps the holdout
  prediction period.

**Entity overlap is expected and reported**, not eliminated: the same customer
can appear in train and holdout at different cutoffs. This is standard for panel
data and is *not* label leakage, because holdout rows are never used in training.

> **Note on the 180-day lookback.** A holdout row's *feature* window reaches back
> 180 days and may include calendar dates that also appear inside train *label*
> windows. That is not leakage — holdout labels are never used in training. The
> decisive condition is the split guarantee above. Both facts are reported by
> `ci.analytics.temporal.dataset_summary(...)`.

---

## 6. Leakage controls (all tested)

1. **Features use only `order_date ≤ cutoff`.** Verified by recomputing
   `recency_days` and `orders_180d` independently on a ~1% sample.
2. **Label uses only `order_date ∈ (cutoff, cutoff+90d]`.** Verified by
   independently recomputing the label on a ~1% sample.
3. **Eligibility** requires a purchase inside the observation window.
4. **Window completeness**: every `label_end ≤ max(order date)` — enforced by
   cutoff bounds and checked.
5. **No identifier features**: `user_id` and `cutoff` are kept for traceability
   only and are explicitly excluded from the feature contract
   (`temporal.FEATURE_COLUMNS`).
6. **Single definition** of "qualifying order" across features, eligibility and
   label — prevents definition-mismatch leakage.
7. **Chronological split** with embargo — no random split as the primary
   validation strategy.
8. **No nulls** in core features or the label.

All seven runtime checks pass (`python -m ci.analytics.temporal`).

---

## 7. Class distribution (measured)

- Total rows: **385,104**
- `future_90d_inactive = 1`: **352,948 (91.65%)**
- `future_90d_inactive = 0`: **32,156 (8.35%)**

Base rates by split: train 93.4%, embargo 90.8%, holdout 88.1%.

**This is a heavily imbalanced target.** Accuracy is therefore meaningless
(a majority-class predictor scores ~92%). Any future model must be judged on
PR-AUC, recall-at-precision, and calibrated probabilities — **not** accuracy or
ROC-AUC alone. No such model is trained here.

---

## 8. Why the base rate is so high (honest limitation)

The churn rate is high because the dataset is **structurally single-purchase**:
~66% of purchasers buy exactly once and **no customer exceeds 4 orders**. For a
one-time buyer, "no purchase in the next 90 days" is almost always true. The
target therefore largely measures *whether a customer returned at all*, not
gradual disengagement. This is a property of the synthetic theLook data, not a
bug in the label. It is documented so that any downstream result is not
over-interpreted.

---

## 9. Train / holdout feasibility

**Feasible.** There is ample history for a genuine chronological split:

- 51 monthly cutoffs spanning 4+ years;
- a 90-day embargo separating train from holdout;
- a clean future holdout of 6 cutoffs / ~106k rows;
- both classes present in every split.

No imbalanced-sampling, SMOTE, or synthetic-label work is performed.

---

## 10. How the dataset is used by the model

- Train on `split = 'train'` rows only.
- Select/tune using time-ordered validation within train (never the holdout).
- Report final metrics on `split = 'holdout'`.
- Keep `user_id`/`cutoff` for traceability and SHAP/attribution joins — never as
  model inputs.