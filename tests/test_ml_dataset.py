"""Dataset tests: feature/target separation, identifiers, temporal split, leakage."""
from __future__ import annotations

from datetime import timedelta

from ci.ml.config import FEATURES, FORBIDDEN_FEATURES, IDS, LABEL
from ci.ml.dataset import temporal_internal_split


def test_feature_contract_has_no_ids_or_label():
    assert set(IDS).isdisjoint(FEATURES)
    assert LABEL not in FEATURES
    assert "future_orders_90d" not in FEATURES


def test_x_contains_only_features(ml_frames):
    for key in ("fit", "embargo", "val", "holdout"):
        X = ml_frames[key].X
        assert list(X.columns) == list(FEATURES)
        assert set(X.columns).isdisjoint(FORBIDDEN_FEATURES)


def test_y_is_the_label(ml_frames):
    assert set(ml_frames["fit"].y.unique()) <= {0, 1}


def test_ids_kept_out_of_x_but_available(ml_frames):
    frame = ml_frames["val"]
    assert list(frame.ids.columns) == list(IDS)
    assert set(IDS).isdisjoint(frame.X.columns)


def test_no_duplicate_customer_cutoff(analytics_con):
    n = analytics_con.execute("""
        SELECT COUNT(*) FROM (
            SELECT user_id, cutoff, COUNT(*) AS c
            FROM churn_training_features GROUP BY 1, 2 HAVING COUNT(*) > 1)
    """).fetchone()[0]
    assert n == 0


def test_temporal_split_is_chronological(ml_frames):
    meta = ml_frames["meta"]
    assert max(meta["fit_cutoffs"]) < min(meta["embargo_cutoffs"])
    assert max(meta["embargo_cutoffs"]) < min(meta["val_cutoffs"])


def test_fit_label_window_precedes_validation(ml_frames):
    meta = ml_frames["meta"]
    assert max(meta["fit_cutoffs"]) + timedelta(days=90) < min(meta["val_cutoffs"])


def test_holdout_is_strictly_after_validation(ml_frames):
    meta = ml_frames["meta"]
    assert min(ml_frames["holdout"].cutoffs) > max(meta["val_cutoffs"])


def test_internal_split_shapes(ml_frames):
    fit, val = ml_frames["fit"], ml_frames["val"]
    assert len(fit) > len(val) > 0
    # both classes present
    assert set(fit.y.unique()) == {0, 1}
    assert set(val.y.unique()) == {0, 1}


def test_temporal_internal_split_is_deterministic(ml_frames):
    """Re-splitting the same train rows yields identical cutoffs."""
    import pandas as pd

    frames = [ml_frames[k] for k in ("fit", "embargo", "val")]
    train_like = pd.concat(
        [pd.concat([f.ids, f.X, f.y.rename(LABEL)], axis=1) for f in frames],
        ignore_index=True,
    )
    _, _, _, meta1 = temporal_internal_split(train_like)
    _, _, _, meta2 = temporal_internal_split(train_like)
    assert meta1 == meta2
    assert meta1["val_cutoffs"] == ml_frames["meta"]["val_cutoffs"]