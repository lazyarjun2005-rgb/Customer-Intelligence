"""Reproducibility tests for the ML layer (no holdout training)."""
from __future__ import annotations

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from ci.ml.config import FEATURES, LABEL
from ci.ml.preprocessing import make_preprocessor


def _fit(X, y) -> Pipeline:
    pipe = Pipeline([
        ("prep", make_preprocessor(scale_numeric=True)),
        ("clf", LogisticRegression(max_iter=200, alpha=1.0, random_state=42)),
    ])
    pipe.fit(X, y)
    return pipe


def test_training_is_deterministic(ml_frames):
    fit = ml_frames["fit"]
    X, y = fit.X.head(3000), fit.y.head(3000)
    a, b = _fit(X, y), _fit(X, y)
    assert np.allclose(a.predict_proba(X)[:, 1], b.predict_proba(X)[:, 1])


def test_frames_are_stable_on_repeated_access(ml_frames):
    for key in ("fit", "val", "holdout"):
        f = ml_frames[key]
        assert f.prevalence == f.prevalence
        assert len(f) == len(f.X) == len(f.y)


def test_feature_columns_unchanged(ml_frames):
    assert list(ml_frames["fit"].X.columns) == list(FEATURES)
    assert ml_frames["fit"].y.name == LABEL


def test_holdout_not_part_of_fit(ml_frames):
    """No holdout cutoff may appear in the fit/validation cutoff sets."""
    holdout_cutoffs = set(ml_frames["holdout"].cutoffs)
    meta = ml_frames["meta"]
    assert holdout_cutoffs.isdisjoint(meta["fit_cutoffs"])
    assert holdout_cutoffs.isdisjoint(meta["val_cutoffs"])
    assert holdout_cutoffs.isdisjoint(meta["embargo_cutoffs"])