# Feature Dictionary — `churn_training_features`

One row per **(customer, cutoff)** for customers eligible at that cutoff.
385,104 rows across 51 monthly cutoffs.

Grain: `user_id` × `cutoff`.
Reference time: `cutoff` (a `DATE`, the first of the month).

Column categories:

- **ID** — identifiers kept for traceability. **Never use as model features.**
- **META** — window/boundary bookkeeping. Not model features.
- **FEATURE** — model inputs. All derived from data **on or before `cutoff`**.
- **LABEL** — the target (and one label-support column that must **never** be a
  feature).

The authoritative feature contract is `ci.analytics.temporal.FEATURE_COLUMNS`;
this table documents it. Types are as loaded in DuckDB.

---

## Identifiers (not features)

| column | type | category | definition |
|---|---|---|---|
| `user_id` | BIGINT | ID | customer key (traceability only) |
| `cutoff` | DATE | ID | snapshot reference date (first of month) |

## Window metadata (not features)

| column | type | category | definition |
|---|---|---|---|
| `observation_start` | TIMESTAMP | META | `cutoff − 180 days` |
| `observation_end` | DATE | META | `= cutoff` |
| `label_end` | TIMESTAMP | META | `cutoff + 90 days` |
| `observation_days` | INTEGER | META | `180` |
| `label_days` | INTEGER | META | `90` |

## Features (all use data with `order_date ≤ cutoff`)

| column | type | definition |
|---|---|---|
| `age` | BIGINT | customer age at cutoff (`users.age`) |
| `gender` | VARCHAR | `users.gender` |
| `country` | VARCHAR | `users.country` |
| `traffic_source` | VARCHAR | acquisition channel (`users.traffic_source`) |
| `tenure_days` | BIGINT | `cutoff − users.created_at` (account age in days) |
| `orders_180d` | BIGINT | distinct qualifying orders in `[cutoff−180d, cutoff]` |
| `net_value_180d` | DOUBLE | net value (`sale_price`, excl. cancelled & returned) in the 180-day window |
| `items_180d` | BIGINT | order items in the 180-day window (non-cancelled orders) |
| `categories_180d` | BIGINT | distinct product categories purchased in the window |
| `products_180d` | BIGINT | distinct products purchased in the window |
| `returned_items_180d` | HUGEINT | returned items in the window |
| `return_rate_180d` | DOUBLE | `returned_items_180d / items_180d` (0 if no items) |
| `recency_days` | BIGINT | `cutoff − last qualifying purchase date` (≤ cutoff; ≥ 0) |
| `lifetime_orders` | BIGINT | distinct qualifying orders ever, up to cutoff |
| `lifetime_net_value` | DOUBLE | lifetime net value up to cutoff |
| `lifetime_items` | BIGINT | lifetime items up to cutoff |
| `lifetime_categories` | BIGINT | lifetime distinct categories up to cutoff |
| `lifetime_products` | BIGINT | lifetime distinct products up to cutoff |
| `days_since_first_purchase` | BIGINT | `cutoff − first purchase date` |
| `avg_order_value` | DOUBLE | `lifetime_net_value / lifetime_orders` |

Categorical features (`age`, `gender`, `country`, `traffic_source`) contain **no
nulls** in the current dataset.

## Label (future window only)

| column | type | category | definition |
|---|---|---|---|
| `future_90d_inactive` | INTEGER | **LABEL** | `1` if **no** qualifying purchase in `(cutoff, cutoff+90d]`, else `0` |
| `future_orders_90d` | BIGINT | **LABEL-SUPPORT — NEVER A FEATURE** | number of qualifying orders in the future window. Derived from the **future**, so using it as an input would be catastrophic leakage. It exists only to audit the label. |

## Split tag (not a feature)

| column | type | definition |
|---|---|---|
| `split` | VARCHAR | `train` / `embargo` / `holdout`, assigned chronologically by cutoff (see `docs/CHURN_LABEL_DEFINITION.md`) |

---

## Leakage guardrails

- Every **FEATURE** column is computed from records with `order_date ≤ cutoff`.
- The **LABEL** and `future_orders_90d` use only records in `(cutoff, cutoff+90d]`.
- `user_id`, `cutoff`, all META columns, `split`, and `future_orders_90d` are
  **not** features. The model-facing feature list is exactly
  `ci.analytics.temporal.FEATURE_COLUMNS`.
- Eligibility (a purchase in the 180-day window) is enforced before a row exists.

## Quick reference — model input matrix

```python
from ci.analytics.temporal import FEATURE_COLUMNS, LABEL_COLUMN, ID_COLUMNS

# X = df[list(FEATURE_COLUMNS)]      # 20 features
# y = df[LABEL_COLUMN]               # future_90d_inactive
# ids = df[list(ID_COLUMNS)]         # traceability only
# train: df[df.split == 'train']; holdout: df[df.split == 'holdout']
```

Categorical features (`gender`, `country`, `traffic_source`) need encoding;
numeric features are already null-free. A churn model is trained from these
features; see `reports/HOLDOUT_RESULTS.md`.