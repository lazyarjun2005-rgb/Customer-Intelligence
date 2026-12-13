"""Preprocessing pipeline.

One impute + one-hot transformer shared by every model; numeric scaling is
optional (needed for the linear model, unnecessary for trees). The transformer
is always fitted on training data only -- fitting on validation/holdout would
leak.
"""
from __future__ import annotations

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from ci.ml.config import CATEGORICAL_FEATURES, NUMERIC_FEATURES


def make_preprocessor(*, scale_numeric: bool) -> ColumnTransformer:
    num_steps: list = [("impute", SimpleImputer(strategy="median"))]
    if scale_numeric:
        num_steps.append(("scale", StandardScaler()))
    num_pipe = Pipeline(num_steps)

    cat_pipe = Pipeline([
        ("impute", SimpleImputer(strategy="most_frequent")),
        ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
    ])

    return ColumnTransformer(
        transformers=[
            ("num", num_pipe, list(NUMERIC_FEATURES)),
            ("cat", cat_pipe, list(CATEGORICAL_FEATURES)),
        ],
        remainder="drop",
        sparse_threshold=0.0,      # dense output: HistGradientBoosting needs dense
    )


def feature_names(preprocessor: ColumnTransformer) -> list[str]:
    """Human-readable output feature names (after one-hot expansion)."""
    return list(preprocessor.get_feature_names_out())