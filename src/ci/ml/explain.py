"""Explainability without SHAP.

SHAP is **not installed**: version 0.54.1 ships no CPython-3.14 (non
free-threaded) Linux wheel (only a free-threaded ``cp314t`` build), so using it
would require a source build on the target laptop. We therefore use:

* **Permutation importance** -- global, model-agnostic, computed on validation.
* **Local occlusion explanations** -- per-customer: replace one feature with a
  reference (median/mode) value and measure the change in predicted churn
  probability. This is a legitimate local attribution, not SHAP.

Permutation importance is measured on a *sample* of validation rows to bound
runtime/memory on the 8 GB machine.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ci.ml.config import RANDOM_STATE


def permutation_importance_table(pipeline, X, y, *, n_repeats: int = 3,
                                 sample: int | None = 20000,
                                 random_state: int = RANDOM_STATE) -> list[dict]:
    """Global permutation importance (ROC-AUC drop) on raw input features."""
    from sklearn.inspection import permutation_importance

    # Align by position (frames may carry non-contiguous indices).
    X = X.reset_index(drop=True)
    y = pd.Series(np.asarray(y)).reset_index(drop=True)
    if sample is not None and len(X) > sample:
        pos = np.random.RandomState(random_state).choice(len(X), sample, replace=False)
        X = X.iloc[pos].reset_index(drop=True)
        y = y.iloc[pos].reset_index(drop=True)

    r = permutation_importance(pipeline, X, y, n_repeats=n_repeats,
                               random_state=random_state, scoring="roc_auc", n_jobs=1)
    table = sorted(zip(X.columns, r.importances_mean, r.importances_std),
                   key=lambda t: -t[1])
    return [{"feature": f, "mean": float(m), "std": float(s)} for f, m, s in table]


def _reference_values(reference: pd.DataFrame) -> dict:
    """Per-feature baseline used when ablating a feature (median / mode)."""
    out = {}
    for col in reference.columns:
        if pd.api.types.is_numeric_dtype(reference[col]):
            out[col] = reference[col].median()
        else:
            out[col] = reference[col].mode().iloc[0]
    return out


def local_explanations(pipeline, X_rows: pd.DataFrame, reference: pd.DataFrame,
                       top_k: int = 6) -> list[dict]:
    """Per-row occlusion attribution: drop in churn probability when a feature is
    replaced by its reference value."""
    baseline = _reference_values(reference)
    base = pipeline.predict_proba(X_rows)[:, 1]
    explanations = []
    for i in range(len(X_rows)):
        row = X_rows.iloc[[i]]
        contributions = []
        for col in X_rows.columns:
            perturbed = row.copy()
            perturbed[col] = baseline[col]
            p_pert = pipeline.predict_proba(perturbed)[:, 1][0]
            contributions.append((col, row[col].iloc[0], float(base[i] - p_pert)))
        contributions.sort(key=lambda t: -abs(t[2]))
        explanations.append({
            "row": int(row.index[0]),
            "predicted_churn_proba": float(base[i]),
            "top_features": contributions[:top_k],
        })
    return explanations