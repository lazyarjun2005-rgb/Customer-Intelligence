"""Dashboard smoke test: every page renders without an exception."""
from __future__ import annotations

from ci.config import REPO_ROOT

PAGE_LABELS = [
    "Executive Overview", "Revenue Analytics", "Customer Intelligence",
    "Retention & Cohorts", "Product Analytics", "Geography & Acquisition",
    "Churn Model Lab", "Data Quality & Method",
]


def test_app_renders_every_page(analytics_con):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(REPO_ROOT / "app.py"), default_timeout=180)
    at.run()
    assert not at.exception, [str(e.value) for e in at.exception]

    for label in PAGE_LABELS:
        at.sidebar.radio[0].set_value(label)
        at.run()
        assert not at.exception, f"{label}: {[str(e.value) for e in at.exception]}"