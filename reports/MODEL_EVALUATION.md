# Model Evaluation

> Generated 2026-12-13T15:41:18+00:00 by `python -m ci.ml.train`.

**Target:** `future_90d_inactive` (90-day inactivity proxy; see `docs/CHURN_LABEL_DEFINITION.md`). Not verified permanent churn.

## Data and temporal split

- Feature table: `churn_training_features` (236,041 train rows, 106,359 holdout rows).
- Model features: **20** (categorical: gender, country, traffic_source; identifiers excluded).
- Label prevalence in this validation set: **91.78%** positive (inactive).

| group | cutoffs | count |
|---|---|---|
| fit | 2019-08-01 … 2022-07-01 (36) | 36 |
| embargo | 2022-08-01 … 2022-09-01 (2) | 2 |
| validation | 2022-10-01 … 2023-01-01 (4) | 4 |

> Time-ordered split: model trained on **fit**, selected on **validation**. An embargo of 90 days separates fit from validation so no fit label window overlaps validation features. The holdout is untouched here.

## Candidate models (validation, threshold = 0.50)

| model | params | acc | bal-acc | prec+ | rec+ | prec− | rec− | F1 macro | ROC-AUC | PR-AUC(+) | PR-AUC(−) | Brier |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| dummy | {"strategy": "prior"} | 0.9178 | 0.5000 | 0.9178 | 1.0000 | 0.0000 | 0.0000 | 0.4786 | 0.5000 | 0.9178 | 0.0822 | 0.0760 |
| logreg | {"max_iter": 1000, "alpha": 1.0, "class_weight": null} | 0.9178 | 0.5000 | 0.9178 | 1.0000 | 0.0000 | 0.0000 | 0.4786 | 0.6025 | 0.9403 | 0.1118 | 0.0756 |
| logreg_balanced | {"max_iter": 1000, "alpha": 1.0, "class_weight": "balanced"} | 0.5916 | 0.5723 | 0.9365 | 0.5954 | 0.1084 | 0.5492 | 0.4545 | 0.6023 | 0.9399 | 0.1112 | 0.2314 |
| rf | {"n_estimators": 150, "max_depth": 10, "min_samples_leaf": 50, "class_weight": null} | 0.9178 | 0.5000 | 0.9178 | 1.0000 | 0.0000 | 0.0000 | 0.4786 | 0.5880 | 0.9398 | 0.1044 | 0.0757 |
| hgb | {"max_iter": 200, "learning_rate": 0.05, "max_depth": 6, "l2_regularization": 1.0} | 0.9178 | 0.5000 | 0.9178 | 1.0000 | 0.0000 | 0.0000 | 0.4786 | 0.5722 | 0.9375 | 0.0969 | 0.0760 |

`prec/rec +` = majority **inactive** class (label 1); `prec/rec −` = minority **active** class (label 0).

## Why accuracy and PR-AUC(+) are misleading here

- The positive (inactive) class is **91.78%** of rows. A constant 'inactive' predictor already achieves that accuracy — high numbers here do **not** imply a useful model.
- The no-skill PR-AUC(+) baseline equals the prevalence (**0.9178**); PR-AUC(−) baseline is **0.0822**. Only **PR-AUC(−)** (active class) and ROC-AUC are informative about discrimination.
- Dummy (prior) model for reference: ROC-AUC 0.5000, balanced accuracy 0.5000.

## Selected model

**logreg** — chosen by validation ROC-AUC (tie-break: minority-class PR-AUC). Exact parameters: `{"max_iter": 1000, "alpha": 1.0, "class_weight": null}`.

## Calibration (isotonic, fitted on validation)

- Expected Calibration Error (ECE): **0.0** — **caveat:** this ECE is measured on the *same* validation rows used to fit the isotonic calibrator, so it is optimistic (in-sample). The honest calibration check is on the holdout (`reports/HOLDOUT_RESULTS.md`).
- Operating threshold (max macro-F1 on calibrated validation): **0.88**
- **Probability resolution:** raw scores are concentrated near the base rate, so the isotonic map collapses them into very few levels (see bins below). The model therefore ranks customers only weakly.

| bin | n | mean_pred | frac_positive |
|---|---|---|---|
| 0.8-0.9 | 11175 | 0.8761 | 0.8761 |
| 0.9-1.0 | 37607 | 0.9302 | 0.9302 |

## Operating thresholds (calibrated validation probabilities)

| threshold | pred_rate | prec+ | rec+ | prec− | rec− | F1 macro | bal-acc |
|---|---|---|---|---|---|---|---|
| 0.5 | 1.000 | 0.9178 | 1.0000 | 0.0000 | 0.0000 | 0.4786 | 0.5000 |
| 0.7 | 1.000 | 0.9178 | 1.0000 | 0.0000 | 0.0000 | 0.4786 | 0.5000 |
| 0.8 | 1.000 | 0.9178 | 1.0000 | 0.0000 | 0.0000 | 0.4786 | 0.5000 |
| 0.9 | 0.771 | 0.9302 | 0.7813 | 0.1239 | 0.3453 | 0.5158 | 0.5633 |
| 0.95 | 0.136 | 0.9560 | 0.1417 | 0.0882 | 0.9272 | 0.2040 | 0.5344 |

## Lift over baseline (top/bottom 10%)

| metric | value |
|---|---|
| k (rows) | 4878 |
| precision(+) top-k | 0.9549 |
| lift(+) vs prevalence | 1.0404 |
| precision(−) bottom-k | 0.1310 |
| lift(−) vs prevalence | 1.5932 |

## Interpretation

The dataset shows only weak, monotone-poor relationships between customer history and 90-day inactivity (see the audit). Discrimination is dominated by a **single feature, `tenure_days`** (see `reports/MODEL_FEATURE_IMPORTANCE.md`), which in this synthetic data correlates with higher inactivity — an artefact, not a causal business signal. The selected model is therefore a **weak discriminator**; it is not claimed to be a production churn predictor. See `reports/HOLDOUT_RESULTS.md` for the single final evaluation.
