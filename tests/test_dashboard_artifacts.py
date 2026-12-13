"""Churn report loading, model artifact loading, and missing-data handling."""
from __future__ import annotations

import pytest

from ci.dashboard import queries
from ci.dashboard.config import MODELS_DIR, REPORTS_DIR


def test_churn_metadata_loads():
    if not (MODELS_DIR / "churn_model_metadata.json").exists():
        pytest.skip("model card missing -- run python -m ci.ml.train")
    md = queries.load_churn_metadata()
    assert md, "model card missing -- run python -m ci.ml.train"
    for key in ("model", "features", "threshold", "target"):
        assert key in md


def test_reports_present():
    for name in ("MODEL_EVALUATION.md", "HOLDOUT_RESULTS.md", "MODEL_FEATURE_IMPORTANCE.md"):
        assert (REPORTS_DIR / name).exists(), name


def test_parse_markdown_tables():
    text = "| a | b |\n|---|---|\n| 1 | 2 |\n| 3 | 4 |\n"
    tables = queries.parse_markdown_tables(text)
    assert tables[0]["headers"] == ["a", "b"]
    assert tables[0]["rows"][0] == {"a": "1", "b": "2"}
    assert len(tables[0]["rows"]) == 2


def test_churn_report_tables_parse():
    art = queries.load_churn_artifacts()
    cand = queries.find_table(art["evaluation"], "model", "roc-auc")
    hold = queries.find_table(art["holdout"], "threshold", "bal-acc")
    conf = queries.find_table(art["holdout"], "pred active")
    imp = queries.find_table(art["importance"], "feature", "mean")
    assert cand and cand["rows"]
    assert hold and hold["rows"]
    assert conf and conf["rows"]
    assert imp and imp["rows"]
    assert any("operating" in r[hold["headers"][0]].lower() for r in hold["rows"])


def test_quality_summary_parses():
    summary = queries.load_quality_summary()
    assert "PASS" in summary and summary["PASS"] > 0


def test_missing_file_is_safe():
    assert queries.load_text(REPORTS_DIR / "does_not_exist.md") == ""


def test_model_artifact_loads():
    path = MODELS_DIR / "churn_model.joblib"
    if not path.exists():
        pytest.skip("model artifact not present (models/ is gitignored)")
    from ci.ml.train import load_bundle

    bundle = load_bundle(path)
    assert hasattr(bundle, "pipeline") and hasattr(bundle, "threshold")
    assert 0.0 <= bundle.threshold <= 1.0