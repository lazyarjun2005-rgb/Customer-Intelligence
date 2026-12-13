"""Data Quality & Methodology page."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from ci.config import DOCS_DIR
from ci.dashboard import components, database, formatting, queries
from ci.dashboard.config import DATASET_NAME, SYNTHETIC_NOTE
from ci.ml.config import FEATURES


def _row(spec) -> dict:
    df = database.query(*spec)
    return {} if df.empty else df.iloc[0].to_dict()


def render() -> None:
    components.page_header(
        "Data Quality & Methodology",
        "Dataset provenance, validation results and the definitions behind every metric.",
    )

    components.insight(
        f"<b>Dataset:</b> {DATASET_NAME} — a fictitious, fully synthetic e-commerce dataset "
        "developed by the Looker team and distributed as a Google BigQuery public dataset. "
        f"{SYNTHETIC_NOTE} No real people or transactions."
    )

    dr = _row(queries.dataset_date_range())
    src = database.query(*queries.source_row_counts())
    ana = database.query(*queries.analytics_row_counts())
    dq = queries.load_quality_summary()

    components.kpi_grid([
        {"label": "Date range",
         "value": f"{dr.get('min_date')} → {dr.get('max_date')}"},
        {"label": "Source rows", "value": formatting.number(int(src['rows'].sum()))},
        {"label": "Source tables", "value": formatting.number(len(src))},
        {"label": "Analytics tables", "value": formatting.number(len(ana))},
        {"label": "Validation PASS", "value": formatting.number(dq.get("PASS"))},
        {"label": "Validation WARN", "value": formatting.number(dq.get("WARN"))},
        {"label": "Validation FAIL", "value": formatting.number(dq.get("FAIL"))},
    ], columns=4)

    col1, col2 = st.columns(2, gap="large")
    with col1:
        components.section("Source table row counts")
        components.table(src.rename(columns={"table_name": "Table", "rows": "Rows"}), height=260)
    with col2:
        components.section("Analytics table row counts")
        components.table(ana.rename(columns={"table_name": "Table", "rows": "Rows"}), height=420)

    # ---- Validation details (WARN/FAIL rows only) ----
    components.section("Validation findings", "Warnings and failures from the quality report.")
    report = queries.load_text(DOCS_DIR / "data_quality_report.md")
    checks = queries.find_table(queries.parse_markdown_tables(report), "status", "description")
    if checks:
        rows = [r for r in checks["rows"]
                if ("WARN" in r.get("status", "") or "FAIL" in r.get("status", ""))]
        if rows:
            components.table(pd.DataFrame(rows), height=260)
        else:
            st.success("No warnings or failures in the latest quality report.")
    else:
        st.info("Quality report not available.")

    components.section("Churn label methodology")
    st.markdown(
        "- **Target:** `future_90d_inactive` = 1 if no qualifying purchase in the 90 days after a cutoff.\n"
        "- **Observation window:** 180 days up to the cutoff (all features).\n"
        "- **Qualifying purchase:** `orders.status <> 'Cancelled'`.\n"
        "- **Eligibility:** at least one qualifying purchase in the 180-day window.\n"
        "- **Split:** chronological train / 90-day embargo / holdout (no random split).\n"
        "- This is an **inactivity proxy**, not verified permanent churn."
    )

    components.section("Model feature definitions", "The 20 inputs used by the churn model.")
    feat = pd.DataFrame({"Feature": list(FEATURES)})
    feat["Type"] = feat["Feature"].map(
        lambda f: "categorical" if f in {"gender", "country", "traffic_source"} else "numeric")
    components.table(feat, height=420)

    components.section("Known limitations")
    st.markdown(
        "- **Synthetic data.** Distributions and dollar values are illustrative, not real.\n"
        "- **Structural single-purchase behaviour.** ~66% of buyers buy once; max 4 orders.\n"
        "- **Timestamp inversions** exist in `order_items` (ship/deliver before created).\n"
        "- **Country encoding variants** (e.g. España/Spain) are preserved, not merged.\n"
        "- **No `events` table** is included in the local mirror (web behaviour out of scope).\n"
        "- **Churn model is weak** (see Churn Model Lab); do not use it for real decisions."
    )
    st.caption("Sources: docs/ANALYTICS_METHODOLOGY.md · docs/CHURN_LABEL_DEFINITION.md · "
               "docs/FEATURE_DICTIONARY.md · docs/MODEL_DATA_AUDIT.md · docs/data_quality_report.md")