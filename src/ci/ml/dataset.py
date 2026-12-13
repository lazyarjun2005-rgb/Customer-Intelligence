"""Dataset loading and temporal splitting for the churn model.

Pulls only the required columns from DuckDB (never the whole raw dataset) and
builds three chronologically ordered groups:

* ``fit``       -- earliest cutoffs within ``split='train'`` (model training)
* ``embargo``   -- cutoffs excluded to prevent label/feature overlap
* ``val``       -- latest cutoffs within ``split='train'`` (model selection)

``holdout`` (``split='holdout'``) is loaded separately and only at the end.

Feature / target separation is enforced here: the returned ``X`` contains exactly
``config.FEATURES``; identifiers and the label are kept separately.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

import duckdb
import pandas as pd

from ci.ml.config import (
    FEATURES, IDS, LABEL, N_VALIDATION_CUTOFFS, INTERNAL_EMBARGO_DAYS,
)


@dataclass
class Frame:
    X: pd.DataFrame
    y: pd.Series
    ids: pd.DataFrame
    cutoffs: list

    def __len__(self) -> int:
        return len(self.X)

    @property
    def prevalence(self) -> float:
        return float(self.y.mean()) if len(self.y) else float("nan")


def _select_columns() -> str:
    cols = ", ".join(f'"{c}"' for c in FEATURES)
    return f'user_id, cutoff, {cols}, "{LABEL}"'


def load_split(con: duckdb.DuckDBPyConnection, split: str) -> pd.DataFrame:
    """Load one split from churn_training_features (only required columns)."""
    sql = (f"SELECT {_select_columns()} FROM churn_training_features "
           f"WHERE split = ? ORDER BY cutoff, user_id")
    return con.execute(sql, [split]).fetchdf()


def to_frame(df: pd.DataFrame) -> Frame:
    """Split a raw dataframe into X / y / ids, asserting the feature contract."""
    missing = set(FEATURES) - set(df.columns)
    if missing:
        raise ValueError(f"missing features: {missing}")
    X = df.loc[:, list(FEATURES)].copy()
    # Hard guard: no identifier / label leakage into X.
    leaked = set(X.columns) & (set(IDS) | {LABEL})
    if leaked:
        raise ValueError(f"forbidden columns in X: {leaked}")
    y = df[LABEL].astype(int)
    ids = df.loc[:, list(IDS)].copy()
    cutoffs = sorted(pd.to_datetime(df["cutoff"]).dt.date.unique().tolist())
    return Frame(X=X, y=y, ids=ids, cutoffs=cutoffs)


def temporal_internal_split(
    train_df: pd.DataFrame,
    *,
    n_val_cutoffs: int = N_VALIDATION_CUTOFFS,
    embargo_days: int = INTERNAL_EMBARGO_DAYS,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    """Chronologically split ``split='train'`` into fit / embargo / validation.

    The first validation cutoff is the (n_val_cutoffs)-th from the end. Any fit
    cutoff whose 90-day label window would reach the validation start is moved
    to the embargo group, so no fit label overlaps the validation period.
    """
    dates = pd.to_datetime(train_df["cutoff"]).dt.date
    cutoffs = sorted(dates.unique())
    if len(cutoffs) <= n_val_cutoffs:
        raise ValueError("not enough train cutoffs for an internal validation split")

    val_cutoffs = cutoffs[-n_val_cutoffs:]
    val_start = val_cutoffs[0]
    fit_limit = val_start - timedelta(days=embargo_days)

    fit_mask = dates <= fit_limit
    val_mask = dates >= val_start
    emb_mask = (~fit_mask) & (~val_mask)

    meta = {
        "fit_cutoffs": sorted(dates[fit_mask].unique().tolist()),
        "embargo_cutoffs": sorted(dates[emb_mask].unique().tolist()),
        "val_cutoffs": val_cutoffs,
        "val_start": val_start,
        "fit_limit": fit_limit,
    }
    return train_df[fit_mask], train_df[emb_mask], train_df[val_mask], meta


def build_frames(con: duckdb.DuckDBPyConnection) -> dict:
    """Load train/holdout and build fit/embargo/val frames. Returns a dict."""
    train_df = load_split(con, "train")
    holdout_df = load_split(con, "holdout")
    fit_df, emb_df, val_df, meta = temporal_internal_split(train_df)
    return {
        "fit": to_frame(fit_df),
        "embargo": to_frame(emb_df),
        "val": to_frame(val_df),
        "holdout": to_frame(holdout_df),
        "meta": meta,
        "train_rows": len(train_df),
        "holdout_rows": len(holdout_df),
    }


def summarize(con: duckdb.DuckDBPyConnection) -> list[tuple]:
    """Per-split row/customer/cutoff/label summary for the audit."""
    return con.execute("""
        SELECT split,
               COUNT(*)                                AS n_rows,
               COUNT(DISTINCT user_id)                 AS n_customers,
               COUNT(DISTINCT cutoff)                  AS n_cutoffs,
               SUM(future_90d_inactive)                AS n_inactive,
               ROUND(AVG(future_90d_inactive), 4)      AS inactive_rate,
               MIN(cutoff)                             AS first_cutoff,
               MAX(cutoff)                             AS last_cutoff
        FROM churn_training_features
        GROUP BY split
        ORDER BY first_cutoff
    """).fetchall()