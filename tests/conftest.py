"""Shared pytest fixtures.

Data-dependent tests skip (rather than fail) when the raw data / warehouse is
absent, so the suite is safe to run before the first pipeline run.
"""
from __future__ import annotations

import json

import pytest

from ci.config import DB_PATH, MANIFEST_PATH


@pytest.fixture(scope="session")
def manifest() -> dict:
    if not MANIFEST_PATH.exists():
        pytest.skip("data/manifest.json missing -- run: python -m ci.pipeline")
    return json.loads(MANIFEST_PATH.read_text())


@pytest.fixture(scope="session")
def con():
    if not DB_PATH.exists():
        pytest.skip("warehouse missing -- run: python -m ci.pipeline")
    from ci.data.warehouse import connect

    connection = connect(read_only=True)
    yield connection
    connection.close()


@pytest.fixture(scope="session")
def analytics_con(con):
    """Read-only connection guaranteed to have every analytics table."""
    from ci.analytics.db import ANALYTICS_TABLES, table_exists

    if not DB_PATH.exists():
        pytest.skip("warehouse missing -- run: python -m ci.pipeline")
    missing = [t for t in ANALYTICS_TABLES if not table_exists(con, t)]
    if missing:
        pytest.skip(f"analytics tables missing ({', '.join(missing)}) "
                    f"-- run: python -m ci.analytics.build")
    return con


@pytest.fixture(scope="session")
def ml_frames(analytics_con):
    """Train/holdout frames built once for the ML tests (read-only)."""
    from ci.ml.dataset import build_frames

    return build_frames(analytics_con)
