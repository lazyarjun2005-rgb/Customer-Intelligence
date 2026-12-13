"""Configuration for the churn ML layer.

Imports the feature contract from the analytics layer so the model and the
dataset can never drift apart.
"""
from __future__ import annotations

from pathlib import Path

from ci.analytics.temporal import (
    FEATURE_COLUMNS, ID_COLUMNS, LABEL_COLUMN,
)
from ci.config import REPO_ROOT

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
MODELS_DIR: Path = REPO_ROOT / "models"
REPORTS_DIR: Path = REPO_ROOT / "reports"
MODEL_PATH: Path = MODELS_DIR / "churn_model.joblib"
MODEL_CARD_PATH: Path = MODELS_DIR / "churn_model_metadata.json"

REPORT_EVALUATION: Path = REPORTS_DIR / "MODEL_EVALUATION.md"
REPORT_IMPORTANCE: Path = REPORTS_DIR / "MODEL_FEATURE_IMPORTANCE.md"
REPORT_HOLDOUT: Path = REPORTS_DIR / "HOLDOUT_RESULTS.md"

# ---------------------------------------------------------------------------
# Feature contract (single source of truth: ci.analytics.temporal)
# ---------------------------------------------------------------------------
LABEL: str = LABEL_COLUMN                       # "future_90d_inactive"
IDS: tuple[str, ...] = ID_COLUMNS               # ("user_id", "cutoff")
FEATURES: tuple[str, ...] = FEATURE_COLUMNS     # 20 model features

CATEGORICAL_FEATURES: tuple[str, ...] = ("gender", "country", "traffic_source")
NUMERIC_FEATURES: tuple[str, ...] = tuple(
    f for f in FEATURES if f not in CATEGORICAL_FEATURES
)

# ---------------------------------------------------------------------------
# Temporal validation
# ---------------------------------------------------------------------------
RANDOM_STATE: int = 42
# Within split='train', the last N cutoffs become time-ordered validation.
N_VALIDATION_CUTOFFS: int = 4
# Embargo (days) between the last fit cutoff and the first validation cutoff.
INTERNAL_EMBARGO_DAYS: int = 90

# Operating thresholds to report (probability of the POSITIVE class = inactive).
REPORT_THRESHOLDS: tuple[float, ...] = (0.50, 0.70, 0.80, 0.90, 0.95)

# Columns that must never be model inputs.
FORBIDDEN_FEATURES: frozenset[str] = frozenset(
    set(IDS) | {LABEL, "future_orders_90d", "split",
                "observation_start", "observation_end", "label_end",
                "observation_days", "label_days"}
)


def ensure_dirs() -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)