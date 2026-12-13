"""Evaluation-metric tests on hand-computable examples."""
from __future__ import annotations

import numpy as np
import pytest

from ci.ml import evaluate as ev


def test_perfect_predictions():
    y = np.array([0, 0, 1, 1])
    p = np.array([0.1, 0.2, 0.9, 0.8])
    m = ev.compute_metrics(y, p, threshold=0.5)
    assert m["accuracy"] == 1.0
    assert m["balanced_accuracy"] == 1.0
    assert m["roc_auc"] == 1.0
    assert m["confusion"] == {"tn": 2, "fp": 0, "fn": 0, "tp": 2}


def test_imbalance_accuracy_vs_balanced():
    """90% positive + constant positive prediction = 0.9 accuracy, 0.5 bal-acc."""
    y = np.array([1] * 90 + [0] * 10)
    p = np.full(100, 0.9)
    m = ev.compute_metrics(y, p, threshold=0.5)
    assert m["accuracy"] == pytest.approx(0.9)
    assert m["balanced_accuracy"] == pytest.approx(0.5)
    assert m["recall_neg"] == 0.0


def test_prevalence_baselines():
    b = ev.prevalence_baselines(np.array([1, 1, 1, 0]))
    assert b["pr_auc_pos_baseline"] == pytest.approx(0.75)
    assert b["pr_auc_neg_baseline"] == pytest.approx(0.25)


def test_calibration_ece_zero_for_perfect_probabilities():
    y = np.array([1, 0, 1, 0])
    p = y.astype(float)                 # probabilities equal outcomes
    cal = ev.calibration_table(y, p, n_bins=10)
    assert cal["ece"] == pytest.approx(0.0, abs=1e-9)


def test_best_threshold_is_at_least_as_good_as_half():
    y = np.array([0, 0, 1, 1, 0, 1, 0, 1])
    p = np.array([0.1, 0.2, 0.8, 0.9, 0.4, 0.7, 0.3, 0.6])
    t = ev.best_macro_f1_threshold(y, p)
    best = ev.compute_metrics(y, p, t)["f1_macro"]
    at_half = ev.compute_metrics(y, p, 0.5)["f1_macro"]
    assert best >= at_half - 1e-12


def test_topk_lift():
    y = np.array([1, 1, 1, 0, 0, 0, 0, 0, 0, 0])
    p = np.array([0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1, 0.0])
    lift = ev.topk_lift(y, p, frac=0.3)          # k = 3
    assert lift["k"] == 3
    assert lift["precision_pos_topk"] == pytest.approx(1.0)
    assert lift["lift_pos"] == pytest.approx(1.0 / y.mean())


def test_pr_auc_reported_for_both_classes():
    y = np.array([1, 1, 0, 0])
    p = np.array([0.9, 0.6, 0.4, 0.1])
    m = ev.compute_metrics(y, p)
    assert 0.0 <= m["pr_auc_pos"] <= 1.0
    assert 0.0 <= m["pr_auc_neg"] <= 1.0
    assert 0.0 <= m["brier"] <= 1.0