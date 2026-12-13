# Reproducibility

This release **contains no dataset rows and no trained model artifacts**. Data and
models are obtained/regenerated locally.

## 1. Obtain the dataset (independently, under its own terms)

The project uses **theLook eCommerce** — a *fictitious, fully synthetic* dataset
developed by the Looker team and distributed as a **Google BigQuery public dataset**
(`bigquery-public-data.thelook_ecommerce`). It has **no formal licence**; the publisher
states the synthetic contents are provided for product discovery, testing and
evaluation. **Do not redistribute the data** — obtain your own copy under the terms you
accept.

Two practical routes (choose one):

**A. Google BigQuery public dataset (canonical).** Requires a Google account; the BigQuery
Sandbox is free (no billing) within the 1 TB/month tier. Export each table to Parquet:

```bash
gcloud auth application-default login
for t in distribution_centers products users orders order_items inventory_items; do
  bq extract --location=US --destination_format=PARQUET --compression=SNAPPY \
    "bigquery-public-data.thelook_ecommerce.$t" \
    "gs://<your-bucket>/thelook/$t/*.parquet"
done
gcloud storage cp -r gs://<your-bucket>/thelook ./download
```

**B. A community CSV mirror** (e.g. the file layout this project ingests). The pipeline
expects the six CSVs under `data/raw/thelook/`. Community mirrors carry no formal licence
either; verify provenance and row counts before use.

> The ingestion step verifies every file against a **git blob SHA-1 and SHA-256** recorded
> in `data/manifest.json`. If you use a different mirror, update `SOURCE_FILES` in
> `src/ci/config.py` (names, expected hashes, sizes) to match your source.

## 2. Get the project code

```bash
git clone <this-repository-url> customer-intelligence
cd customer-intelligence
```

## 3. Set up the environment

```bash
uv venv .venv
uv pip install -r requirements.txt
uv pip install -e .        # optional
```

Python 3.11+ is required (3.14 tested). On CPUs without AVX2 (e.g. Intel Ivy Bridge),
keep **DuckDB 1.5.6** — 2.0.x wheels crash with an illegal instruction.

## 4. Build the data foundation and analytics

Place the six CSVs in `data/raw/thelook/`, then:

```bash
python -m ci.data.ingestion      # download/verify raw CSVs -> data/manifest.json
python -m ci.pipeline            # warehouse + validation + analytics (one command)
```

## 5. Regenerate the model locally

Model artifacts are **not** shipped. Train and evaluate (writes `models/` and `reports/`,
which are gitignored):

```bash
python -m ci.ml.train
```

This reproduces a deliberately **weak** model (see `README.md`); the exact numbers may
drift slightly with library versions. The churn dataset and label definition are rebuilt
deterministically by `python -m ci.analytics.temporal`.

## 6. Run the dashboard

```bash
streamlit run app.py
```

## 7. Run the tests

```bash
python -m pytest
```

Data-dependent tests skip automatically when `data/` or `warehouse/` is absent, so a
fresh clone can run the suite before any data is present.

## Expected scale (reference)

| | |
|---|---|
| Source rows | 926,820 (6 tables) |
| Raw CSV size | ~145 MB |
| Parquet size | ~19 MB |
| DuckDB warehouse | ~77 MB |
| Peak RAM (analytics build) | ~0.8 GB |
| Python | 3.14.10 |
