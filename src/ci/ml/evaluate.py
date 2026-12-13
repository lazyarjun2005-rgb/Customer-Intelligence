"""Imbalance-aware evaluation metrics, calibration and threshold analysis.

Conventions
-----------
The **positive class** (label 1) is ``future_90d_inactive`` (churn proxy). In this
dataset it is the *majority* (~91%), which is the opposite of the usual churn
setup, so we report metrics for **both** classes and never rely on accuracy.
"""
from __future__ import annotations

import numpy as np
from sklearn.metrics import (
    accuracy_score, average_precision_score, balanced_accuracy_score,
    brier_score_loss, confusion_matrix, f1_score, log_loss, precision_score,
    recall_score, roc_auc_score,
)


def compute_metrics(y_true, proba, threshold: float = 0.5) -> dict:
    """Full metric bundle at one operating threshold.

    ``proba`` is the predicted probability of the positive (inactive) class.
    """
    y = np.asarray(y_true).astype(int)
    p = np.asarray(proba, dtype=float)
    yhat = (p >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, yhat, labels=[0, 1]).ravel()
    return {
        "n": int(len(y)),
        "prevalence_positive": float(y.mean()),
        "threshold": float(threshold),
        "accuracy": float(accuracy_score(y, yhat)),
        "balanced_accuracy": float(balanced_accuracy_score(y, yhat)),
        "precision_pos": float(precision_score(y, yhat, pos_label=1, zero_division=0)),
        "recall_pos": float(recall_score(y, yhat, pos_label=1, zero_division=0)),
        "f1_pos": float(f1_score(y, yhat, pos_label=1, zero_division=0)),
        "precision_neg": float(precision_score(y, yhat, pos_label=0, zero_division=0)),
        "recall_neg": float(recall_score(y, yhat, pos_label=0, zero_division=0)),
        "f1_neg": float(f1_score(y, yhat, pos_label=0, zero_division=0)),
        "f1_macro": float(f1_score(y, yhat, average="macro", zero_division=0)),
        "roc_auc": float(roc_auc_score(y, p)),
        "pr_auc_pos": float(average_precision_score(y, p)),
        "pr_auc_neg": float(average_precision_score(1 - y, 1 - p)),
        "brier": float(brier_score_loss(y, p)),
        "log_loss": float(log_loss(y, np.clip(p, 1e-6, 1 - 1e-6))),
        "confusion": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }


def prevalence_baselines(y_true) -> dict:
    y = np.asarray(y_true)
    pos = float(y.mean())
    return {"pr_auc_pos_baseline": pos, "pr_auc_neg_baseline": 1 - pos}


def calibration_table(y_true, proba, n_bins: int = 10) -> dict:
    """Equal-width reliability table + Expected Calibration Error."""
    y = np.asarray(y_true, dtype=float)
    p = np.asarray(proba, dtype=float)
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1], right=True), 0, n_bins - 1)
    rows, ece, total = [], 0.0, len(y)
    for b in range(n_bins):
        mask = idx == b
        n = int(mask.sum())
        if n == 0:
            continue
        mean_pred = float(p[mask].mean())
        frac_pos = float(y[mask].mean())
        ece += (n / total) * abs(frac_pos - mean_pred)
        rows.append({"bin": f"{edges[b]:.1f}-{edges[b+1]:.1f}", "n": n,
                     "mean_pred": round(mean_pred, 4), "frac_pos": round(frac_pos, 4)})
    return {"bins": rows, "ece": round(float(ece), 4)}


def threshold_table(y_true, proba, thresholds) -> list[dict]:
    """Per-threshold confusion, precision/recall for both classes, and macro-F1."""
    out = []
    for t in thresholds:
        m = compute_metrics(y_true, proba, threshold=t)
        out.append({
            "threshold": float(t),
            "pred_positive_rate": float((np.asarray(proba) >= t).mean()),
            "precision_pos": m["precision_pos"], "recall_pos": m["recall_pos"],
            "precision_neg": m["precision_neg"], "recall_neg": m["recall_neg"],
            "f1_macro": m["f1_macro"], "balanced_accuracy": m["balanced_accuracy"],
        })
    return out


def best_macro_f1_threshold(y_true, proba, *, lo: float = 0.01, hi: float = 0.99,
                            steps: int = 99) -> float:
    """Threshold maximising macro-F1 (balanced across both classes)."""
    best_t, best = 0.5, -1.0
    for t in np.linspace(lo, hi, steps):
        f = f1_score(y_true, (np.asarray(proba) >= t).astype(int),
                     average="macro", zero_division=0)
        if f > best:
            best, best_t = f, float(t)
    return best_t


def topk_lift(y_true, proba, *, frac: float = 0.10) -> dict:
    """Precision@k and lift over the prevalence baseline, for each class."""
    y = np.asarray(y_true).astype(int)
    p = np.asarray(proba, dtype=float)
    k = max(1, int(len(y) * frac))
    order = np.argsort(-p)                       # highest churn prob first
    top_pos = y[order[:k]]
    bottom_neg = 1 - y[order[-k:]]               # lowest churn prob = active
    prev_pos = y.mean()
    prev_neg = 1 - prev_pos
    prec_pos = float(top_pos.mean())
    prec_neg = float(bottom_neg.mean())
    return {
        "k": k, "frac": frac,
        "precision_pos_topk": prec_pos,
        "lift_pos": prec_pos / prev_pos if prev_pos else None,
        "precision_neg_bottomk": prec_neg,
        "lift_neg": prec_neg / prev_neg if prev_neg else None,
    }