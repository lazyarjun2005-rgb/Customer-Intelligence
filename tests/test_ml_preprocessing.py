"""Preprocessing tests: shapes, unseen categories, determinism, no NaNs."""
from __future__ import annotations

import numpy as np

from ci.ml.preprocessing import make_preprocessor


def test_output_is_finite_and_consistent(ml_frames):
    prep = make_preprocessor(scale_numeric=True)
    X = ml_frames["fit"].X.head(300)
    Xt = prep.fit_transform(X)
    assert Xt.shape[0] == 300
    assert np.isfinite(Xt).all()
    assert len(prep.get_feature_names_out()) == Xt.shape[1]


def test_unseen_category_is_handled(ml_frames):
    prep = make_preprocessor(scale_numeric=False)
    prep.fit(ml_frames["fit"].X.head(300))
    X = ml_frames["fit"].X.head(5).copy()
    X["country"] = "Atlantis"          # not present in training
    Xt = prep.transform(X)
    assert Xt.shape[0] == 5
    assert np.isfinite(Xt).all()


def test_preprocessing_is_deterministic(ml_frames):
    X = ml_frames["fit"].X.head(200)
    a = make_preprocessor(scale_numeric=True).fit_transform(X)
    b = make_preprocessor(scale_numeric=True).fit_transform(X)
    assert np.allclose(a, b)


def test_scaling_changes_numeric_only(ml_frames):
    """With scaling the numeric block should be ~zero-mean, unit-variance."""
    X = ml_frames["fit"].X.head(500)
    prep = make_preprocessor(scale_numeric=True)
    Xt = prep.fit_transform(X)
    names = list(prep.get_feature_names_out())
    num_idx = [i for i, n in enumerate(names) if n.startswith("num__")]
    block = Xt[:, num_idx]
    assert np.allclose(block.mean(axis=0), 0.0, atol=1e-6)
    assert np.allclose(block.std(axis=0), 1.0, atol=1e-6)