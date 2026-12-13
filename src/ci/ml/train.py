"""Model training, time-ordered selection, calibration and persistence.

Flow
----
1. Load frames (fit / embargo / validation / holdout) -- holdout untouched.
2. Train baseline candidates on ``fit``; evaluate on time-ordered ``validation``.
3. Select the best model by **validation ROC-AUC** (threshold-independent),
   tie-broken by minority-class (active) PR-AUC.
4. Fit isotonic calibration on validation predictions.
5. Select the operating threshold on calibrated validation predictions
   (max macro-F1, balancing both classes).
6. Persist the model bundle + a JSON model card.
7. Evaluate the frozen bundle **once** on ``holdout`` (unless ``--no-holdout``).

Run::

    python -m ci.ml.train --no-holdout    # development: fit/val only
    python -m ci.ml.train                 # final: adds the single holdout evaluation
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import IsotonicRegression
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from ci.data.warehouse import connect as open_db
from ci.ml import evaluate as ev
from ci.ml import explain
from ci.ml.config import (
    FEATURES, LABEL, MODEL_CARD_PATH, MODEL_PATH, RANDOM_STATE,
    REPORT_EVALUATION, REPORT_HOLDOUT, REPORT_IMPORTANCE,
    REPORT_THRESHOLDS, ensure_dirs,
)
from ci.ml.dataset import build_frames
from ci.ml.preprocessing import make_preprocessor


# ---------------------------------------------------------------------------
# Candidates
# ---------------------------------------------------------------------------
def _models() -> dict[str, dict]:
    def pipe(est, scale: bool) -> Pipeline:
        return Pipeline([("prep", make_preprocessor(scale_numeric=scale)), ("clf", est)])

    return {
        "dummy": {
            "pipeline": pipe(DummyClassifier(strategy="prior", random_state=RANDOM_STATE), False),
            "scale_numeric": False,
            "params": {"strategy": "prior"},
        },
        "logreg": {
            "pipeline": pipe(LogisticRegression(max_iter=1000, alpha=1.0,
                                                random_state=RANDOM_STATE), True),
            "scale_numeric": True,
            "params": {"max_iter": 1000, "alpha": 1.0, "class_weight": None},
        },
        "logreg_balanced": {
            "pipeline": pipe(LogisticRegression(max_iter=1000, alpha=1.0,
                                                class_weight="balanced",
                                                random_state=RANDOM_STATE), True),
            "scale_numeric": True,
            "params": {"max_iter": 1000, "alpha": 1.0, "class_weight": "balanced"},
        },
        "rf": {
            "pipeline": pipe(RandomForestClassifier(
                n_estimators=150, max_depth=10, min_samples_leaf=50,
                n_jobs=1, random_state=RANDOM_STATE), False),
            "scale_numeric": False,
            "params": {"n_estimators": 150, "max_depth": 10,
                       "min_samples_leaf": 50, "class_weight": None},
        },
        "hgb": {
            "pipeline": pipe(HistGradientBoostingClassifier(
                max_iter=200, learning_rate=0.05, max_depth=6,
                l2_regularization=1.0, random_state=RANDOM_STATE), False),
            "scale_numeric": False,
            "params": {"max_iter": 200, "learning_rate": 0.05,
                       "max_depth": 6, "l2_regularization": 1.0},
        },
    }


# ---------------------------------------------------------------------------
# Bundle
# ---------------------------------------------------------------------------
@dataclass
class ModelBundle:
    name: str
    pipeline: Pipeline
    isotonic: IsotonicRegression | None
    threshold: float
    features: list[str]

    def raw_proba(self, X: pd.DataFrame) -> np.ndarray:
        return self.pipeline.predict_proba(X)[:, 1]

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        raw = self.raw_proba(X)
        if self.isotonic is None:
            return raw
        return np.clip(self.isotonic.predict(raw), 0.0, 1.0)


def save_bundle(bundle: ModelBundle, path=MODEL_PATH) -> None:
    joblib.dump(bundle, path)


def load_bundle(path=MODEL_PATH) -> ModelBundle:
    """Load a bundle, tolerating artifacts pickled while the module ran as __main__.

    ``python -m ci.ml.train`` defines ``ModelBundle`` in ``__main__``, so older
    joblib artifacts reference ``__main__.ModelBundle``. We register the class
    under that name (if absent) before unpickling so the artifact is portable
    across processes. This never retrains or alters the model.
    """
    import __main__

    if not hasattr(__main__, "ModelBundle"):
        __main__.ModelBundle = ModelBundle
    return joblib.load(path)


# ---------------------------------------------------------------------------
# Training / selection
# ---------------------------------------------------------------------------
def train_candidates(fit, val) -> dict[str, dict]:
    results: dict[str, dict] = {}
    for name, spec in _models().items():
        t0 = time.time()
        model = spec["pipeline"]
        model.fit(fit.X, fit.y)
        proba = model.predict_proba(val.X)[:, 1]
        metrics = ev.compute_metrics(val.y, proba, threshold=0.5)
        metrics["fit_seconds"] = round(time.time() - t0, 1)
        results[name] = {"pipeline": model, "metrics": metrics,
                         "val_proba": proba, "params": spec["params"],
                         "fit_seconds": metrics["fit_seconds"]}
        print(f"  [{name:<16}] ROC-AUC={metrics['roc_auc']:.4f}  "
              f"PR-AUC(active)={metrics['pr_auc_neg']:.4f}  "
              f"bal-acc={metrics['balanced_accuracy']:.4f}  ({metrics['fit_seconds']}s)")
    return results


def select_best(results: dict[str, dict]) -> str:
    """Best validation ROC-AUC; tie-break on minority-class PR-AUC."""
    candidates = {k: v for k, v in results.items() if k != "dummy"}
    return max(candidates,
               key=lambda k: (candidates[k]["metrics"]["roc_auc"],
                              candidates[k]["metrics"]["pr_auc_neg"]))


def calibrate(pipeline: Pipeline, val) -> IsotonicRegression:
    raw = pipeline.predict_proba(val.X)[:, 1]
    return IsotonicRegression(out_of_bounds="clip").fit(raw, val.y)


# ---------------------------------------------------------------------------
# Report helpers
# ---------------------------------------------------------------------------
def _md_table(headers: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def _f(x, nd=4):
    return "—" if x is None else f"{x:.{nd}f}"


def _pct(x, nd=2):
    return "—" if x is None else f"{x*100:.{nd}f}%"


def _split_block(meta: dict) -> str:
    def rng(cs):
        return f"{cs[0]} … {cs[-1]} ({len(cs)})" if cs else "—"
    return _md_table(
        ["group", "cutoffs", "count"],
        [["fit", rng(meta["fit_cutoffs"]), len(meta["fit_cutoffs"])],
         ["embargo", rng(meta["embargo_cutoffs"]), len(meta["embargo_cutoffs"])],
         ["validation", rng(meta["val_cutoffs"]), len(meta["val_cutoffs"])]],
    )


def write_evaluation_report(results, best_name, bundle, val, frames, calibration,
                            threshold_rows, lift, baselines) -> None:
    meta = frames["meta"]
    lines = ["# Model Evaluation\n",
             f"> Generated {datetime.now(timezone.utc).isoformat(timespec='seconds')} "
             f"by `python -m ci.ml.train`.\n",
             "**Target:** `future_90d_inactive` (90-day inactivity proxy; see "
             "`docs/CHURN_LABEL_DEFINITION.md`). Not verified permanent churn.\n",
             "## Data and temporal split\n",
             f"- Feature table: `churn_training_features` "
             f"({frames['train_rows']:,} train rows, {frames['holdout_rows']:,} holdout rows).",
             f"- Model features: **{len(FEATURES)}** (categorical: gender, country, "
             f"traffic_source; identifiers excluded).",
             f"- Label prevalence in this validation set: "
             f"**{_pct(val.prevalence)}** positive (inactive).\n",
             _split_block(meta), "",
             "> Time-ordered split: model trained on **fit**, selected on **validation**. "
             "An embargo of 90 days separates fit from validation so no fit label "
             "window overlaps validation features. The holdout is untouched here.\n",
             "## Candidate models (validation, threshold = 0.50)\n",
             _md_table(
                 ["model", "params", "acc", "bal-acc", "prec+", "rec+", "prec−", "rec−",
                  "F1 macro", "ROC-AUC", "PR-AUC(+)", "PR-AUC(−)", "Brier"],
                 [[n,
                   json.dumps(d["params"]),
                   _f(d["metrics"]["accuracy"]), _f(d["metrics"]["balanced_accuracy"]),
                   _f(d["metrics"]["precision_pos"]), _f(d["metrics"]["recall_pos"]),
                   _f(d["metrics"]["precision_neg"]), _f(d["metrics"]["recall_neg"]),
                   _f(d["metrics"]["f1_macro"]), _f(d["metrics"]["roc_auc"]),
                   _f(d["metrics"]["pr_auc_pos"]), _f(d["metrics"]["pr_auc_neg"]),
                   _f(d["metrics"]["brier"])]
                  for n, d in results.items()]), "",
             "`prec/rec +` = majority **inactive** class (label 1); "
             "`prec/rec −` = minority **active** class (label 0).\n",
             "## Why accuracy and PR-AUC(+) are misleading here\n",
             f"- The positive (inactive) class is **{_pct(val.prevalence)}** of rows. "
             "A constant 'inactive' predictor already achieves that accuracy — high "
             "numbers here do **not** imply a useful model.",
             f"- The no-skill PR-AUC(+) baseline equals the prevalence "
             f"(**{_f(baselines['pr_auc_pos_baseline'])}**); PR-AUC(−) baseline is "
             f"**{_f(baselines['pr_auc_neg_baseline'])}**. Only **PR-AUC(−)** (active "
             "class) and ROC-AUC are informative about discrimination.",
             f"- Dummy (prior) model for reference: ROC-AUC "
             f"{_f(results['dummy']['metrics']['roc_auc'])}, balanced accuracy "
             f"{_f(results['dummy']['metrics']['balanced_accuracy'])}.\n",
             "## Selected model\n",
             f"**{best_name}** — chosen by validation ROC-AUC "
             f"(tie-break: minority-class PR-AUC). Exact parameters: "
             f"`{json.dumps(results[best_name]['params'])}`.\n",
             "## Calibration (isotonic, fitted on validation)\n",
             f"- Expected Calibration Error (ECE): **{calibration['ece']}** "
             "— **caveat:** this ECE is measured on the *same* validation rows used "
             "to fit the isotonic calibrator, so it is optimistic (in-sample). The "
             "honest calibration check is on the holdout "
             "(`reports/HOLDOUT_RESULTS.md`).",
             f"- Operating threshold (max macro-F1 on calibrated validation): "
             f"**{bundle.threshold}**",
             "- **Probability resolution:** raw scores are concentrated near the "
             "base rate, so the isotonic map collapses them into very few levels "
             "(see bins below). The model therefore ranks customers only weakly.\n",
             _md_table(["bin", "n", "mean_pred", "frac_positive"],
                       [[b["bin"], b["n"], b["mean_pred"], b["frac_pos"]]
                        for b in calibration["bins"]]), "",
             "## Operating thresholds (calibrated validation probabilities)\n",
             _md_table(["threshold", "pred_rate", "prec+", "rec+", "prec−", "rec−",
                        "F1 macro", "bal-acc"],
                       [[r["threshold"], _f(r["pred_positive_rate"], 3),
                         _f(r["precision_pos"]), _f(r["recall_pos"]),
                         _f(r["precision_neg"]), _f(r["recall_neg"]),
                         _f(r["f1_macro"]), _f(r["balanced_accuracy"])]
                        for r in threshold_rows]), "",
             "## Lift over baseline (top/bottom 10%)\n",
             _md_table(["metric", "value"],
                       [["k (rows)", lift["k"]],
                        ["precision(+) top-k", _f(lift["precision_pos_topk"])],
                        ["lift(+) vs prevalence", _f(lift["lift_pos"])],
                        ["precision(−) bottom-k", _f(lift["precision_neg_bottomk"])],
                        ["lift(−) vs prevalence", _f(lift["lift_neg"])]]), "",
             "## Interpretation\n",
             "The dataset shows only weak, monotone-poor relationships between "
             "customer history and 90-day inactivity (see the audit). Discrimination "
             "is dominated by a **single feature, `tenure_days`** (see "
             "`reports/MODEL_FEATURE_IMPORTANCE.md`), which in this synthetic data "
             "correlates with higher inactivity — an artefact, not a causal business "
             "signal. The selected model is therefore a **weak discriminator**; it is "
             "not claimed to be a production churn predictor. See "
             "`reports/HOLDOUT_RESULTS.md` for the single final evaluation."]
    REPORT_EVALUATION.write_text("\n".join(lines) + "\n")


def write_importance_report(importance_rows, local_examples, best_name) -> None:
    lines = ["# Model Feature Importance\n",
             f"> Permutation importance (ROC-AUC drop) for **{best_name}**, measured "
             "on a validation sample. Generated by `python -m ci.ml.train`.\n",
             "## Global permutation importance\n",
             _md_table(["rank", "feature", "mean ΔROC-AUC", "std"],
                       [[i + 1, r["feature"], _f(r["mean"]), _f(r["std"])]
                        for i, r in enumerate(importance_rows)]), "",
             "Positive values mean shuffling that feature **reduces** ROC-AUC "
             "(i.e. the model relies on it). Values near zero mean little/no signal.\n",
             "## Local explanations (occlusion, not SHAP)\n",
             "For each sampled customer, churn probability is recomputed after "
             "replacing one feature with its reference (median/mode) value; the "
             "delta is the feature's local contribution.\n"]
    for ex in local_examples:
        lines.append(f"**customer index {ex['row']}** — predicted churn prob "
                     f"{ex['predicted_churn_proba']:.3f}\n")
        lines.append(_md_table(["feature", "value", "Δ churn prob"],
                               [[f, v, _f(d, 4)] for f, v, d in ex["top_features"]]))
        lines.append("")
    lines += ["## SHAP limitation\n",
              "SHAP was **not used**: `shap==0.54.1` provides no CPython-3.14 "
              "(non free-threaded) Linux wheel, so it would require a source build "
              "on the target laptop. Permutation importance and occlusion "
              "attribution are used instead and are documented as such."]
    REPORT_IMPORTANCE.write_text("\n".join(lines) + "\n")


def write_holdout_report(bundle, holdout, holdout_metrics_raw, holdout_metrics_cal,
                         calibration, lift, baselines) -> None:
    lines = ["# Holdout Results (evaluated once)\n",
             f"> Generated {datetime.now(timezone.utc).isoformat(timespec='seconds')}. "
             "The holdout was evaluated **exactly once** with the frozen model, "
             "threshold and calibrator selected on validation.\n",
             f"- Model: **{bundle.name}**; threshold: **{bundle.threshold}**; "
             f"calibration: isotonic.",
             f"- Holdout rows: **{holdout_metrics_raw['n']:,}**; "
             f"positive (inactive) prevalence: **{_pct(holdout_metrics_raw['prevalence_positive'])}**.\n",
             "## Metrics (calibrated probabilities)\n",
             _md_table(
                 ["threshold", "acc", "bal-acc", "prec+", "rec+", "prec−", "rec−",
                  "F1 macro", "ROC-AUC", "PR-AUC(+)", "PR-AUC(−)", "Brier"],
                 [["0.50 (raw cut)",
                   _f(holdout_metrics_raw["accuracy"]), _f(holdout_metrics_raw["balanced_accuracy"]),
                   _f(holdout_metrics_raw["precision_pos"]), _f(holdout_metrics_raw["recall_pos"]),
                   _f(holdout_metrics_raw["precision_neg"]), _f(holdout_metrics_raw["recall_neg"]),
                   _f(holdout_metrics_raw["f1_macro"]), _f(holdout_metrics_raw["roc_auc"]),
                   _f(holdout_metrics_raw["pr_auc_pos"]), _f(holdout_metrics_raw["pr_auc_neg"]),
                   _f(holdout_metrics_raw["brier"])],
                  [f"{bundle.threshold} (operating)",
                   _f(holdout_metrics_cal["accuracy"]), _f(holdout_metrics_cal["balanced_accuracy"]),
                   _f(holdout_metrics_cal["precision_pos"]), _f(holdout_metrics_cal["recall_pos"]),
                   _f(holdout_metrics_cal["precision_neg"]), _f(holdout_metrics_cal["recall_neg"]),
                   _f(holdout_metrics_cal["f1_macro"]), _f(holdout_metrics_cal["roc_auc"]),
                   _f(holdout_metrics_cal["pr_auc_pos"]), _f(holdout_metrics_cal["pr_auc_neg"]),
                   _f(holdout_metrics_cal["brier"])]]), "",
             "Note: the 0.50 row uses **raw** probabilities; the operating row uses "
             "**isotonic-calibrated** probabilities. ROC-AUC / PR-AUC / Brier are "
             "threshold-independent but differ marginally between the rows because "
             "isotonic calibration introduces ties.\n",
             "## Confusion matrix at the operating threshold\n",
             _md_table(["", "pred active (0)", "pred inactive (1)"],
                       [["actual active (0)",
                         holdout_metrics_cal["confusion"]["tn"],
                         holdout_metrics_cal["confusion"]["fp"]],
                        ["actual inactive (1)",
                         holdout_metrics_cal["confusion"]["fn"],
                         holdout_metrics_cal["confusion"]["tp"]]]), "",
             "## Baselines and calibration\n",
             _md_table(["metric", "value"],
                       [["PR-AUC(+) baseline (prevalence)", _f(baselines["pr_auc_pos_baseline"])],
                        ["PR-AUC(−) baseline", _f(baselines["pr_auc_neg_baseline"])],
                        ["calibration ECE", calibration["ece"]],
                        ["lift(+) top 10%", _f(lift["lift_pos"])],
                        ["lift(−) bottom 10%", _f(lift["lift_neg"])]]), "",
             "## Honest conclusion\n",
             "The model is a **weak discriminator** on unseen future cutoffs. "
             "Accuracy is dominated by the ~88–92% inactive base rate and must be "
             "ignored. Discrimination (ROC-AUC) and the minority-class PR-AUC are "
             "modest, consistent with the weak feature/label relationships found in "
             "the data audit. This dataset supports a demonstration pipeline, not a "
             "deployable churn predictor."]
    REPORT_HOLDOUT.write_text("\n".join(lines) + "\n")


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Train & evaluate the churn model.")
    parser.add_argument("--no-holdout", action="store_true",
                        help="fit/validate only; do not touch the holdout")
    args = parser.parse_args(argv)

    ensure_dirs()
    t_start = time.time()

    con = open_db(read_only=True)
    try:
        frames = build_frames(con)
    finally:
        con.close()
    fit, val, holdout, meta = frames["fit"], frames["val"], frames["holdout"], frames["meta"]

    print(f"fit={len(fit):,} rows ({fit.prevalence:.3%} inactive) | "
          f"val={len(val):,} ({val.prevalence:.3%}) | holdout={len(holdout):,} "
          f"({holdout.prevalence:.3%})")
    print(f"fit cutoffs: {meta['fit_cutoffs'][0]}..{meta['fit_cutoffs'][-1]} | "
          f"val cutoffs: {meta['val_cutoffs'][0]}..{meta['val_cutoffs'][-1]}")

    print("\nTraining candidates (validation = time-ordered):")
    results = train_candidates(fit, val)
    best_name = select_best(results)
    print(f"\nSelected: {best_name}")

    # Calibrate on validation, pick threshold on calibrated validation
    iso = calibrate(results[best_name]["pipeline"], val)
    bundle = ModelBundle(name=best_name, pipeline=results[best_name]["pipeline"],
                         isotonic=iso, threshold=0.5, features=list(FEATURES))
    cal_val = bundle.predict_proba(val.X)
    bundle.threshold = round(ev.best_macro_f1_threshold(val.y, cal_val), 4)

    calibration = ev.calibration_table(val.y, cal_val)
    threshold_rows = ev.threshold_table(val.y, cal_val, REPORT_THRESHOLDS)
    lift = ev.topk_lift(val.y, cal_val, frac=0.10)
    baselines = ev.prevalence_baselines(val.y)

    write_evaluation_report(results, best_name, bundle, val, frames, calibration,
                            threshold_rows, lift, baselines)
    print(f"Wrote {REPORT_EVALUATION}")

    # Explainability (validation sample)
    imp = explain.permutation_importance_table(
        bundle.pipeline, val.X, val.y, n_repeats=3, sample=20000)
    order = np.argsort(-cal_val)
    hi = val.X.iloc[order[:3]]
    lo = val.X.iloc[order[-3:]]
    sample_X = pd.concat([hi, lo])
    local = explain.local_explanations(bundle.pipeline, sample_X, reference=fit.X)
    write_importance_report(imp, local, best_name)
    print(f"Wrote {REPORT_IMPORTANCE}")

    # Persist
    save_bundle(bundle)
    card = {
        "model": best_name,
        "params": results[best_name]["params"],
        "features": list(FEATURES),
        "target": LABEL,
        "threshold": bundle.threshold,
        "calibration": "isotonic (fit on validation)",
        "fit_cutoffs": [str(d) for d in meta["fit_cutoffs"]],
        "embargo_cutoffs": [str(d) for d in meta["embargo_cutoffs"]],
        "validation_cutoffs": [str(d) for d in meta["val_cutoffs"]],
        "validation_roc_auc": results[best_name]["metrics"]["roc_auc"],
        "prevalence_validation": val.prevalence,
        "sklearn_version": __import__("sklearn").__version__,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    MODEL_CARD_PATH.write_text(json.dumps(card, indent=2) + "\n")
    print(f"Saved model bundle -> {MODEL_PATH}")
    print(f"Saved model card   -> {MODEL_CARD_PATH}")

    if not args.no_holdout:
        raw_hold = bundle.raw_proba(holdout.X)
        cal_hold = bundle.predict_proba(holdout.X)
        m_raw = ev.compute_metrics(holdout.y, raw_hold, threshold=0.5)
        m_cal = ev.compute_metrics(holdout.y, cal_hold, threshold=bundle.threshold)
        cal_h = ev.calibration_table(holdout.y, cal_hold)
        lift_h = ev.topk_lift(holdout.y, cal_hold, frac=0.10)
        base_h = ev.prevalence_baselines(holdout.y)
        write_holdout_report(bundle, holdout, m_raw, m_cal, cal_h, lift_h, base_h)
        print(f"\nHOLDOUT (evaluated once): ROC-AUC={m_raw['roc_auc']:.4f}  "
              f"PR-AUC(-)={m_raw['pr_auc_neg']:.4f}  bal-acc={m_cal['balanced_accuracy']:.4f}")
        print(f"Wrote {REPORT_HOLDOUT}")

    print(f"\nDone in {time.time()-t_start:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())