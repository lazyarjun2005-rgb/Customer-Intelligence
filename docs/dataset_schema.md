# Dataset Schema (as loaded into DuckDB)

> **Auto-generated** by `python -m ci.data.warehouse` from the actual warehouse tables. Do not edit by hand.

- Source dataset: `bigquery-public-data.thelook_ecommerce` (synthetic; see `docs/DATA_DICTIONARY.md`)
- Warehouse: `warehouse/ecommerce.duckdb`
- Derived `ANALYSIS_DATE`: **2024-01-22** (day after the latest observed timestamp)
- Generated: 2026-12-13T16:00:54+00:00

## Row counts

| table | rows |
|---|---:|
| `distribution_centers` | 10 |
| `products` | 29,120 |
| `users` | 100,000 |
| `orders` | 125,226 |
| `order_items` | 181,759 |
| `inventory_items` | 490,705 |

## `distribution_centers`

| column | type | nullable |
|---|---|---|
| `id` | `BIGINT` | YES |
| `name` | `VARCHAR` | YES |
| `latitude` | `DOUBLE` | YES |
| `longitude` | `DOUBLE` | YES |

## `products`

| column | type | nullable |
|---|---|---|
| `id` | `BIGINT` | YES |
| `cost` | `DOUBLE` | YES |
| `category` | `VARCHAR` | YES |
| `name` | `VARCHAR` | YES |
| `brand` | `VARCHAR` | YES |
| `retail_price` | `DOUBLE` | YES |
| `department` | `VARCHAR` | YES |
| `sku` | `VARCHAR` | YES |
| `distribution_center_id` | `BIGINT` | YES |

## `users`

| column | type | nullable |
|---|---|---|
| `id` | `BIGINT` | YES |
| `first_name` | `VARCHAR` | YES |
| `last_name` | `VARCHAR` | YES |
| `email` | `VARCHAR` | YES |
| `age` | `BIGINT` | YES |
| `gender` | `VARCHAR` | YES |
| `state` | `VARCHAR` | YES |
| `street_address` | `VARCHAR` | YES |
| `postal_code` | `VARCHAR` | YES |
| `city` | `VARCHAR` | YES |
| `country` | `VARCHAR` | YES |
| `latitude` | `DOUBLE` | YES |
| `longitude` | `DOUBLE` | YES |
| `traffic_source` | `VARCHAR` | YES |
| `created_at` | `TIMESTAMP` | YES |

## `orders`

| column | type | nullable |
|---|---|---|
| `order_id` | `BIGINT` | YES |
| `user_id` | `BIGINT` | YES |
| `status` | `VARCHAR` | YES |
| `gender` | `VARCHAR` | YES |
| `created_at` | `TIMESTAMP` | YES |
| `returned_at` | `TIMESTAMP` | YES |
| `shipped_at` | `TIMESTAMP` | YES |
| `delivered_at` | `TIMESTAMP` | YES |
| `num_of_item` | `BIGINT` | YES |

## `order_items`

| column | type | nullable |
|---|---|---|
| `id` | `BIGINT` | YES |
| `order_id` | `BIGINT` | YES |
| `user_id` | `BIGINT` | YES |
| `product_id` | `BIGINT` | YES |
| `inventory_item_id` | `BIGINT` | YES |
| `status` | `VARCHAR` | YES |
| `created_at` | `TIMESTAMP` | YES |
| `shipped_at` | `TIMESTAMP` | YES |
| `delivered_at` | `TIMESTAMP` | YES |
| `returned_at` | `TIMESTAMP` | YES |
| `sale_price` | `DOUBLE` | YES |

## `inventory_items`

| column | type | nullable |
|---|---|---|
| `id` | `BIGINT` | YES |
| `product_id` | `BIGINT` | YES |
| `created_at` | `TIMESTAMP` | YES |
| `sold_at` | `TIMESTAMP` | YES |
| `cost` | `DOUBLE` | YES |
| `product_category` | `VARCHAR` | YES |
| `product_name` | `VARCHAR` | YES |
| `product_brand` | `VARCHAR` | YES |
| `product_retail_price` | `DOUBLE` | YES |
| `product_department` | `VARCHAR` | YES |
| `product_sku` | `VARCHAR` | YES |
| `product_distribution_center_id` | `BIGINT` | YES |
