# Data Dictionary — theLook eCommerce

**Dataset:** `bigquery-public-data.thelook_ecommerce` — "TheLook", a *fictitious*
e-commerce clothing site developed by the **Looker** team.
**Contents:** synthetic / fabricated. No real people, no real transactions.
**Local mirror:** `marcelFRO/ecommerce-analytics` (`data/raw/`), which preserves the
removed `recruit41/ecommerce-dataset` CSV mirror.
**Licence:** no formal licence is published for the dataset (the Kaggle upstream
records it as *"Unknown"*). The publisher states the synthetic contents are
*"provided to industry practitioners for the purpose of product discovery, testing,
and evaluation."* Used here locally for that purpose only; **not redistributed and
kept out of version control** (see `.gitignore`).

> Column names/types below are the **actual** schema loaded into DuckDB — see
> `docs/dataset_schema.md` for the machine-generated, authoritative column list
> and types, and `data/manifest.json` for the verified file hashes.

Legend: **PII** = personally-identifiable-shaped (even though synthetic) — exclude
from any committed artefact or report. **PK** = primary key. **FK** = foreign key.

---

## `distribution_centers` — warehouse locations
| column | type | key | notes |
|---|---|---|---|
| `id` | BIGINT | PK | |
| `name` | VARCHAR | | e.g. "Houston TX" |
| `latitude` | DOUBLE | | |
| `longitude` | DOUBLE | | |

## `products` — product catalogue (one row per SKU)
| column | type | key | notes |
|---|---|---|---|
| `id` | BIGINT | PK | |
| `cost` | DOUBLE | | unit cost (COGS) |
| `category` | VARCHAR | | e.g. Jeans, Suits |
| `name` | VARCHAR | | product name |
| `brand` | VARCHAR | | |
| `retail_price` | DOUBLE | | list price |
| `department` | VARCHAR | | Men / Women |
| `sku` | VARCHAR | | stock-keeping unit |
| `distribution_center_id` | BIGINT | FK → `distribution_centers.id` | |

## `users` — customers
| column | type | key | notes |
|---|---|---|---|
| `id` | BIGINT | PK | |
| `first_name` | VARCHAR | **PII** | |
| `last_name` | VARCHAR | **PII** | |
| `email` | VARCHAR | **PII** | never export |
| `age` | BIGINT | | may be NULL for some rows |
| `gender` | VARCHAR | | F / M |
| `state` | VARCHAR | | |
| `street_address` | VARCHAR | **PII** | never export |
| `postal_code` | VARCHAR | **PII-ish** | |
| `city` | VARCHAR | | |
| `country` | VARCHAR | | includes encoding duplicates (e.g. "España" vs "Spain") |
| `latitude` | DOUBLE | | |
| `longitude` | DOUBLE | | |
| `traffic_source` | VARCHAR | | acquisition channel (Search, Organic, Facebook, Display, Email) |
| `created_at` | TIMESTAMP | | account creation |

## `orders` — order headers (one row per order)
| column | type | key | notes |
|---|---|---|---|
| `order_id` | BIGINT | PK | |
| `user_id` | BIGINT | FK → `users.id` | |
| `status` | VARCHAR | | Complete / Shipped / Processing / Cancelled / Returned |
| `gender` | VARCHAR | | gender recorded on the order |
| `created_at` | TIMESTAMP | | order placement |
| `returned_at` | TIMESTAMP | | NULL if not returned |
| `shipped_at` | TIMESTAMP | | |
| `delivered_at` | TIMESTAMP | | |
| `num_of_item` | BIGINT | | number of line items |

## `order_items` — line items (one row per item in an order)
| column | type | key | notes |
|---|---|---|---|
| `id` | BIGINT | PK | |
| `order_id` | BIGINT | FK → `orders.order_id` | |
| `user_id` | BIGINT | FK → `users.id` | |
| `product_id` | BIGINT | FK → `products.id` | |
| `inventory_item_id` | BIGINT | FK → `inventory_items.id` | |
| `status` | VARCHAR | | Complete / Shipped / Processing / Cancelled / Returned |
| `created_at` | TIMESTAMP | | |
| `shipped_at` | TIMESTAMP | | known data-gen artifact: can precede `created_at` |
| `delivered_at` | TIMESTAMP | | known data-gen artifact: can precede `created_at` |
| `returned_at` | TIMESTAMP | | |
| `sale_price` | DOUBLE | | realised line-item price (revenue) |

## `inventory_items` — physical stock units (one row per unit)
| column | type | key | notes |
|---|---|---|---|
| `id` | BIGINT | PK | |
| `product_id` | BIGINT | FK → `products.id` | |
| `created_at` | TIMESTAMP | | unit added to stock |
| `sold_at` | TIMESTAMP | | NULL = still in stock |
| `cost` | DOUBLE | | landed unit cost |
| `product_category` | VARCHAR | | denormalised copy |
| `product_name` | VARCHAR | | denormalised copy |
| `product_brand` | VARCHAR | | denormalised copy |
| `product_retail_price` | DOUBLE | | denormalised copy |
| `product_department` | VARCHAR | | denormalised copy |
| `product_sku` | VARCHAR | | denormalised copy |
| `product_distribution_center_id` | BIGINT | FK → `distribution_centers.id` | |

---

## Known data-generation artifacts (verified in `docs/data_quality_report.md`)

These are **properties of the synthetic dataset**, not pipeline defects. They are
reported, never silently dropped.

1. **Timestamp inversions in `order_items`** — a share of rows have `shipped_at`
   and/or `delivered_at` earlier than `created_at`. Consequence: use `orders` (not
   `order_items`) for delivery-time analysis; keep `order_items` for monetary value.
2. **Non-final workflow status on old orders** — many 2019–2021 orders are still
   `Shipped`/`Processing`. Consequence: revenue filters typically use
   `status IN ('Complete','Shipped','Processing')` and exclude `Cancelled`/`Returned`.
3. **Country encoding duplicates** — the same country may appear under a localised
   and an English name (e.g. `España`/`Spain`). Normalise before geographic analysis.
4. **Duplicate-looking order items** — identical `user_id + created_at + product_id +
   sale_price` groups exist; investigate before treating any composite key as unique.

## Derivation rules (applied downstream)
- **`ANALYSIS_DATE`** is derived at build time as the day after the latest observed
  timestamp (never hard-coded); recorded in `docs/dataset_schema.md` and the manifest.
- **Revenue** = `SUM(order_items.sale_price)` for non-cancelled, non-returned items.
- **COGS** = `inventory_items.cost` joined via `order_items.inventory_item_id`.
