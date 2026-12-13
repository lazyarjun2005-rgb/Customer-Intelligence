"""Central configuration for the Customer Intelligence project.

All paths, source definitions and constants live here so that the ingestion,
validation, warehouse and analytics layers share one source of truth.

No network access, no databases and no heavy imports are performed at import
time -- this module must stay importable in any context.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
# src/ci/config.py  ->  parents[0] = src/ci, parents[1] = src, parents[2] = repo root
REPO_ROOT: Path = Path(__file__).resolve().parents[2]

SRC_DIR: Path = REPO_ROOT / "src"
DOCS_DIR: Path = REPO_ROOT / "docs"
TESTS_DIR: Path = REPO_ROOT / "tests"

DATA_DIR: Path = REPO_ROOT / "data"
RAW_DIR: Path = DATA_DIR / "raw" / "thelook"
PARQUET_DIR: Path = DATA_DIR / "parquet" / "thelook"
MANIFEST_PATH: Path = DATA_DIR / "manifest.json"

WAREHOUSE_DIR: Path = REPO_ROOT / "warehouse"
DB_PATH: Path = WAREHOUSE_DIR / "ecommerce.duckdb"

SCHEMA_DOC_PATH: Path = DOCS_DIR / "dataset_schema.md"
QUALITY_REPORT_PATH: Path = DOCS_DIR / "data_quality_report.md"

# ---------------------------------------------------------------------------
# Dataset source
# ---------------------------------------------------------------------------
# theLook eCommerce (fictitious, synthetic) -- Google BigQuery public dataset
# `bigquery-public-data.thelook_ecommerce`, mirrored to GitHub as CSVs.
#
# Chosen no-auth mirror: marcelFRO/ecommerce-analytics (MIT) `data/raw/`,
# which preserves the removed `recruit41/ecommerce-dataset` CSV mirror.
# The `users` and `distribution_centers` files are byte-identical (same git
# blob SHA) to a second independent mirror, which is our fidelity cross-check.
SOURCE_REPO: str = "marcelFRO/ecommerce-analytics"
SOURCE_REF: str = "main"
SOURCE_SUBPATH: str = "data/raw"
SOURCE_BASE_URL: str = (
    f"https://raw.githubusercontent.com/{SOURCE_REPO}/{SOURCE_REF}/{SOURCE_SUBPATH}"
)
UPSTREAM_DATASET: str = "bigquery-public-data.thelook_ecommerce"


@dataclass(frozen=True)
class SourceFile:
    """A single raw source file with its expected integrity metadata."""

    name: str            # logical table / file stem, e.g. "users"
    filename: str        # e.g. "users.csv"
    git_blob_sha: str    # expected git blob SHA-1 (from the GitHub tree API)
    size_bytes: int      # expected byte size (from the GitHub tree API)
    # Community-reported row count from the upstream docs, used only as a
    # sanity check -- NOT treated as ground truth (see data_quality_report.md).
    expected_rows: int | None = None
    load_order: int = field(default=100)

    @property
    def url(self) -> str:
        return f"{SOURCE_BASE_URL}/{self.filename}"


# Git blob SHAs and sizes captured from the GitHub tree API for
# marcelFRO/ecommerce-analytics@main:data/raw (2026-12-13).
_SOURCE_FILES: tuple[SourceFile, ...] = (
    SourceFile("distribution_centers", "distribution_centers.csv",
               "10bf1684304357d75e5ec6987176497b1d81fef3", 369, 10, load_order=10),
    SourceFile("products", "products.csv",
               "021d3409dff90a4d353e2f653641a39fa4c41ff6", 4_323_029, 29_120, load_order=20),
    SourceFile("users", "users.csv",
               "66015cdf4c30190d807ce980ca2e26e6297241c2", 16_761_963, 100_000, load_order=30),
    SourceFile("orders", "orders.csv",
               "ff44f836fde4e26356f79e1b8e116594c2385a5e", 10_285_920, 125_226, load_order=40),
    SourceFile("order_items", "order_items.csv",
               "2b6671035153cb58fd23ece1c18b127c91ac8f53", 19_856_490, 181_759, load_order=50),
    SourceFile("inventory_items", "inventory_items.csv",
               "a67d56ac79af3ce589c0bc8d4f54f5497f74aa7f", 93_935_926, 490_705, load_order=60),
)

SOURCE_FILES: dict[str, SourceFile] = {f.name: f for f in _SOURCE_FILES}
# Deterministic load order: dimensions before facts.
LOAD_ORDER: tuple[str, ...] = tuple(
    f.name for f in sorted(_SOURCE_FILES, key=lambda f: (f.load_order, f.name))
)

# ---------------------------------------------------------------------------
# Warehouse settings
# ---------------------------------------------------------------------------
DUCKDB_MEMORY_LIMIT: str = "2GB"      # cap DuckDB RSS on an 8 GB / no-swap box
DUCKDB_THREADS: int = 2               # conservative cap for low-memory machines
DUCKDB_TEMP_DIR: Path = WAREHOUSE_DIR / "tmp"

# ZIP compression keeps the warehouse small with negligible CPU cost.
PARQUET_COMPRESSION: str = "zstd"

# Derived business constants (final values are computed from the data at build
# time in warehouse.py; these are documented defaults only).
CHURN_RECENCY_DAYS: int = 90


def ensure_dirs() -> None:
    """Create the project's data/warehouse directories if missing."""
    for path in (RAW_DIR, PARQUET_DIR, WAREHOUSE_DIR, DUCKDB_TEMP_DIR):
        path.mkdir(parents=True, exist_ok=True)
