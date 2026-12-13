"""Model persistence tests: save -> load -> identical predictions."""
from __future__ import annotations

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from ci.ml.preprocessing import make_preprocessor
from ci.ml.train import ModelBundle, load_bundle, save_bundle


def _trained_bundle(ml_frames) -> tuple[ModelBundle, object]:
    fit = ml_frames["fit"]
    X = fit.X.head(4000)
    y = fit.y.head(4000)
    pipe = Pipeline([
        ("prep", make_preprocessor(scale_numeric=True)),
        ("clf", LogisticRegression(max_iter=200, alpha=1.0, random_state=42)),
    ])
    pipe.fit(X, y)
    bundle = ModelBundle(name="logreg", pipeline=pipe, isotonic=None,
                         threshold=0.88, features=list(X.columns))
    return bundle, X


def test_save_load_roundtrip(ml_frames, tmp_path):
    bundle, X = _trained_bundle(ml_frames)
    path = tmp_path / "model.joblib"
    save_bundle(bundle, path)
    loaded = load_bundle(path)
    assert loaded.name == "logreg"
    assert loaded.threshold == 0.88
    assert loaded.features == bundle.features
    assert np.allclose(bundle.predict_proba(X.head(64)),
                       loaded.predict_proba(X.head(64)))


def test_predict_proba_is_bounded(ml_frames):
    bundle, X = _trained_bundle(ml_frames)
    p = bundle.predict_proba(X.head(100))
    assert p.min() >= 0.0 and p.max() <= 1.0
    assert p.shape == (100,)


def test_raw_proba_matches_pipeline(ml_frames):
    bundle, X = _trained_bundle(ml_frames)
    assert np.allclose(bundle.raw_proba(X.head(20)),
                       bundle.pipeline.predict_proba(X.head(20))[:, 1])