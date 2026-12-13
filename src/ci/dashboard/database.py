"""Read-only DuckDB access for the dashboard.

* One cached read-only connection is reused (``@st.cache_resource``).
* Query results are cached (``@st.cache_data``) and guarded by a lock so the
  shared connection is never used concurrently.
* Raw facts are never pulled wholesale; pages run aggregated SQL.
"""
from __future__ import annotations

import threading

import duckdb
import pandas as pd
import streamlit as st

from ci.config import DB_PATH

_LOCK = threading.Lock()


def connect() -> duckdb.DuckDBPyConnection:
    """Plain read-only connection (also used by tests)."""
    con = duckdb.connect(str(DB_PATH), read_only=True)
    con.execute("SET TimeZone = 'UTC'")
    return con


@st.cache_resource(show_spinner=False)
def get_connection() -> duckdb.DuckDBPyConnection:
    return connect()


@st.cache_data(show_spinner=False)
def query(sql: str, params: tuple = ()) -> pd.DataFrame:
    """Run a parameterised query and return a DataFrame (cached)."""
    con = get_connection()
    with _LOCK:
        return con.execute(sql, list(params)).df()


def scalar(sql: str, params: tuple = ()):
    df = query(sql, params)
    if df.empty:
        return None
    return df.iloc[0, 0]


def fetch(sql: str, params: tuple = ()) -> pd.DataFrame:
    """Uncached execution (used by tests / one-off checks)."""
    con = connect()
    try:
        return con.execute(sql, list(params)).df()
    finally:
        con.close()


def clear_caches() -> None:
    st.cache_data.clear()
    st.cache_resource.clear()