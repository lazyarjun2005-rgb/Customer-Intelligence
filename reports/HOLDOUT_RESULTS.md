# Holdout Results (evaluated once)

> Generated 2026-12-13T15:41:25+00:00. The holdout was evaluated **exactly once** with the frozen model, threshold and calibrator selected on validation.

- Model: **logreg**; threshold: **0.88**; calibration: isotonic.
- Holdout rows: **106,359**; positive (inactive) prevalence: **88.09%**.

## Metrics (calibrated probabilities)

| threshold | acc | bal-acc | prec+ | rec+ | prec− | rec− | F1 macro | ROC-AUC | PR-AUC(+) | PR-AUC(−) | Brier |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.50 (raw cut) | 0.8809 | 0.5000 | 0.8809 | 1.0000 | 0.0000 | 0.0000 | 0.4683 | 0.6595 | 0.9302 | 0.1869 | 0.1075 |
| 0.88 (operating) | 0.7676 | 0.5808 | 0.9019 | 0.8260 | 0.2069 | 0.3355 | 0.5591 | 0.6587 | 0.9274 | 0.1836 | 0.1036 |

Note: the 0.50 row uses **raw** probabilities; the operating row uses **isotonic-calibrated** probabilities. ROC-AUC / PR-AUC / Brier are threshold-independent but differ marginally between the rows because isotonic calibration introduces ties.

## Confusion matrix at the operating threshold

|  | pred active (0) | pred inactive (1) |
|---|---|---|
| actual active (0) | 4252 | 8420 |
| actual inactive (1) | 16301 | 77386 |

## Baselines and calibration

| metric | value |
|---|---|
| PR-AUC(+) baseline (prevalence) | 0.8809 |
| PR-AUC(−) baseline | 0.1191 |
| calibration ECE | 0.0355 |
| lift(+) top 10% | 1.0913 |
| lift(−) bottom 10% | 1.8349 |

## Honest conclusion

The model is a **weak discriminator** on unseen future cutoffs. Accuracy is dominated by the ~88–92% inactive base rate and must be ignored. Discrimination (ROC-AUC) and the minority-class PR-AUC are modest, consistent with the weak feature/label relationships found in the data audit. This dataset supports a demonstration pipeline, not a deployable churn predictor.
