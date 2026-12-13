"""Customer-churn machine-learning layer.

Modules
-------
config         paths, feature lists, temporal-validation constants
dataset        load churn_training_features and build fit/validation/holdout frames
preprocessing  sklearn ColumnTransformer (impute + one-hot + optional scaling)
evaluate       imbalance-aware metrics, calibration, threshold analysis
train          baseline models, time-ordered selection, calibration, persistence
explain        permutation importance + local (perturbation) explanations

The target ``future_90d_inactive`` is a 90-day inactivity proxy (see
docs/CHURN_LABEL_DEFINITION.md). No model is claimed to predict permanent churn.
"""