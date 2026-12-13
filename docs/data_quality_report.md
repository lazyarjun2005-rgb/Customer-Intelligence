# Data Quality Report

> **Auto-generated** by `python -m ci.data.validation` from the DuckDB warehouse. Every figure is measured, not assumed.

- Generated: 2026-12-13T16:00:55+00:00
- Source: `data/raw/thelook/*.csv` (immutable, hash-verified) → `warehouse/ecommerce.duckdb`

## Summary

| status | checks |
|---|---:|
| ✅ PASS | 27 |
| ⚠️ WARN | 5 |
| ❌ FAIL | 0 |
| ℹ️ INFO | 19 |

## Row counts

| table | rows |
|---|---:|
| `distribution_centers` | 10 |
| `products` | 29,120 |
| `users` | 100,000 |
| `orders` | 125,226 |
| `order_items` | 181,759 |
| `inventory_items` | 490,705 |

## Checks

| # | area | table | description | value | status | detail |
|---|---|---|---|---|---|---|
| 1 | Primary key | `distribution_centers` | `id` unique (total vs distinct) | 10 / 10 | ✅ PASS |  |
| 2 | Primary key | `products` | `id` unique (total vs distinct) | 29,120 / 29,120 | ✅ PASS |  |
| 3 | Primary key | `users` | `id` unique (total vs distinct) | 100,000 / 100,000 | ✅ PASS |  |
| 4 | Primary key | `orders` | `order_id` unique (total vs distinct) | 125,226 / 125,226 | ✅ PASS |  |
| 5 | Primary key | `order_items` | `id` unique (total vs distinct) | 181,759 / 181,759 | ✅ PASS |  |
| 6 | Primary key | `inventory_items` | `id` unique (total vs distinct) | 490,705 / 490,705 | ✅ PASS |  |
| 7 | Nulls | `users` | columns containing NULLs | 0 | ✅ PASS | no NULLs across 6 checked columns |
| 8 | Nulls | `orders` | columns containing NULLs | 0 | ✅ PASS | no NULLs across 5 checked columns |
| 9 | Nulls | `order_items` | columns containing NULLs | 0 | ✅ PASS | no NULLs across 8 checked columns |
| 10 | Nulls | `products` | columns containing NULLs | 2 of 9 | ⚠️ WARN | name=2, brand=24 (of 29,120 rows) |
| 11 | Nulls | `inventory_items` | columns containing NULLs | 1 of 5 | ⚠️ WARN | sold_at=308,946 (of 490,705 rows) |
| 12 | Nulls | `distribution_centers` | columns containing NULLs | 0 | ✅ PASS | no NULLs across 4 checked columns |
| 13 | Referential integrity | `orders.user_id` | values missing in users.id | 0 | ✅ PASS |  |
| 14 | Referential integrity | `order_items.order_id` | values missing in orders.order_id | 0 | ✅ PASS |  |
| 15 | Referential integrity | `order_items.user_id` | values missing in users.id | 0 | ✅ PASS |  |
| 16 | Referential integrity | `order_items.product_id` | values missing in products.id | 0 | ✅ PASS |  |
| 17 | Referential integrity | `order_items.inventory_item_id` | values missing in inventory_items.id | 0 | ✅ PASS |  |
| 18 | Referential integrity | `products.distribution_center_id` | values missing in distribution_centers.id | 0 | ✅ PASS |  |
| 19 | Referential integrity | `inventory_items.product_id` | values missing in products.id | 0 | ✅ PASS |  |
| 20 | Timestamps | `orders` | `shipped_at` precedes `created_at` | 0 | ✅ PASS |  |
| 21 | Timestamps | `orders` | `delivered_at` precedes `created_at` | 0 | ✅ PASS |  |
| 22 | Timestamps | `orders` | `returned_at` precedes `created_at` | 0 | ✅ PASS |  |
| 23 | Timestamps | `order_items` | `shipped_at` precedes `created_at` | 35872 | ⚠️ WARN |  |
| 24 | Timestamps | `order_items` | `delivered_at` precedes `created_at` | 6099 | ⚠️ WARN |  |
| 25 | Timestamps | `order_items` | `returned_at` precedes `created_at` | 650 | ⚠️ WARN |  |
| 26 | Timestamps | `inventory_items` | `sold_at` precedes `created_at` | 0 | ✅ PASS |  |
| 27 | Monetary | `order_items` | `sale_price` < 0 | 0 | ✅ PASS | zeros=0 |
| 28 | Monetary | `products` | `cost` < 0 | 0 | ✅ PASS | zeros=0 |
| 29 | Monetary | `products` | `retail_price` < 0 | 0 | ✅ PASS | zeros=0 |
| 30 | Monetary | `inventory_items` | `cost` < 0 | 0 | ✅ PASS | zeros=0 |
| 31 | Monetary | `products` | retail_price < cost | 0 | ✅ PASS |  |
| 32 | Status | `orders` | `status` distribution | 5 | ℹ️ INFO | Shipped=37,577, Complete=31,354, Processing=25,156, Cancelled=18,609, Returned=12,530 |
| 33 | Status | `order_items` | `status` distribution | 5 | ℹ️ INFO | Shipped=54,440, Complete=45,609, Processing=36,388, Cancelled=27,090, Returned=18,232 |
| 34 | Customers | `orders` | orders with NULL user_id | 0 | ✅ PASS |  |
| 35 | Customers | `users` | users with >= 1 order (of total) | 80,044 / 100,000 | ℹ️ INFO | never purchased = 19,956 |
| 36 | Date range | `users` | `created_at` min/max | 2019-01-02 00:06:00 .. 2024-01-16 19:46:14.316147 | ℹ️ INFO |  |
| 37 | Date range | `orders` | `created_at` min/max | 2019-01-06 05:30:00 .. 2024-01-17 19:46:14.316147 | ℹ️ INFO |  |
| 38 | Date range | `order_items` | `created_at` min/max | 2019-01-06 02:25:41 .. 2024-01-21 18:02:23.533893 | ℹ️ INFO |  |
| 39 | Date range | `inventory_items` | `created_at` min/max | 2018-11-08 04:14:18 .. 2024-01-21 03:29:15.939041 | ℹ️ INFO |  |
| 40 | Duplicates | `order_items` | user+created_at+product+price groups with >1 row | 0 | ℹ️ INFO | expected >0 for synthetic data; investigate if used as a transaction key |
| 41 | Duplicates | `orders` | user+created_at groups with >1 order | 906 | ℹ️ INFO |  |
| 42 | Categorical | `products` | distinct `category` values | 26 | ℹ️ INFO |  |
| 43 | Categorical | `products` | distinct `department` values | 2 | ℹ️ INFO |  |
| 44 | Categorical | `users` | distinct `country` values | 16 | ℹ️ INFO |  |
| 45 | Categorical | `users` | distinct `gender` values | 2 | ℹ️ INFO |  |
| 46 | Categorical | `users` | distinct `traffic_source` values | 5 | ℹ️ INFO |  |
| 47 | Categorical | `orders` | distinct `gender` values | 2 | ℹ️ INFO |  |
| 48 | Categorical | `orders` | distinct `status` values | 5 | ℹ️ INFO |  |
| 49 | Categorical | `order_items` | distinct `status` values | 5 | ℹ️ INFO |  |
| 50 | Cross-check | `order_items` | distinct orders referenced vs orders table | 125,226 / 125,226 | ℹ️ INFO |  |
| 51 | Cross-check | `inventory_items` | unsold units (sold_at IS NULL) | 308946 | ℹ️ INFO | of 490,705 total |

## Notes on interpretation

- **WARN** on timestamp ordering reflects a known theLook data-generation artifact (ship/deliver timestamps can precede order creation), not a pipeline bug.
- **INFO** rows are descriptive distributions recorded for the record; they are neither pass nor fail.
- Where a hard check (**FAIL**) is present, the underlying rows are preserved — no records are silently discarded. Remediation is documented in `docs/DATA_DICTIONARY.md`.
