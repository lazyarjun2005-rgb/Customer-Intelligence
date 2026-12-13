"""Churn Model Lab — reads the existing model card and reports (no retraining)."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ci.dashboard import components, database, formatting, queries
from ci.dashboard.config import CHURN_WARNING


def _val(row: dict, headers: list[str], contains: str, occ: int = 0):
    idxs = [i for i, h in enumerate(headers) if contains in h]
    if not idxs or occ >= len(idxs):
        return None
    return row.get(headers[idxs[occ]])


def _num(x):
    try:
        return float(str(x).replace(",", ""))
    except (TypeError, ValueError):
        return None


def render() -> None:
    components.page_header(
        "Churn Model Lab",
        "Experimental model card, metrics and limitations — read directly from the existing "
        "training reports. Nothing is retrained or recalibrated here.",
    )
    components.warning(CHURN_WARNING)

    art = queries.load_churn_artifacts()
    md = art["metadata"]
    if not md:
        st.info("Model card not found. Run `python -m ci.ml.train` first.")
        return

    hold = queries.find_table(art["holdout"], "threshold", "bal-acc")
    op = None
    if hold:
        headers = hold["headers"]
        op = next((r for r in hold["rows"] if "operating" in r[headers[0]].lower()),
                  hold["rows"][-1])

    # ---- Headline metrics (holdout, operating threshold) ----
    if op:
        h = hold["headers"]
        components.kpi_grid([
            {"label": "Holdout ROC-AUC", "value": formatting.decimal(_num(_val(op, h, "ROC-AUC")), 3),
             "help": "Discrimination (0.5 = chance)"},
            {"label": "PR-AUC active (minority)",
             "value": formatting.decimal(_num(_val(op, h, "PR-AUC", 1)), 3),
             "help": "Informative minority metric"},
            {"label": "Balanced accuracy", "value": formatting.decimal(_num(_val(op, h, "bal-acc")), 3)},
            {"label": "Operating threshold", "value": str(op[h[0]]).split()[0]},
            {"label": "Brier score", "value": formatting.decimal(_num(_val(op, h, "Brier")), 3),
             "help": "Probability error (lower is better)"},
        ], columns=5)

    components.insight(
        "<b>Reading the metrics.</b> The target is <b>inactive = positive (1)</b>; "
        "<b>active = negative (0)</b>. In this dataset inactive is the <b>majority</b> "
        "(~88–92%), so accuracy and PR-AUC(+) look high for a useless model. The honest "
        "signals are <b>ROC-AUC</b> and <b>PR-AUC(active)</b> against their prevalence "
        "baselines. This model is a <b>weak discriminator</b>; treat probabilities as "
        "experimental, not as business predictions."
    )

    # ---- Model card ----
    components.section("Model card")
    col1, col2 = st.columns([3, 2], gap="large")
    with col1:
        card = pd.DataFrame([
            ["Model", md.get("model", "—")],
            ["Parameters", str(md.get("params", "—"))],
            ["Target", md.get("target", "—")],
            ["Calibration", md.get("calibration", "—")],
            ["Operating threshold", md.get("threshold", "—")],
            ["Validation ROC-AUC", formatting.decimal(md.get("validation_roc_auc"), 4)],
            ["Validation prevalence", formatting.percent_fraction(md.get("prevalence_validation"))],
            ["scikit-learn", md.get("sklearn_version", "—")],
        ], columns=["Field", "Value"])
        card["Value"] = card["Value"].astype(str)
        components.table(card, height=320)
    with col2:
        fit = md.get("fit_cutoffs") or []
        val = md.get("validation_cutoffs") or []
        st.markdown(
            f"**Training period:** {fit[0] if fit else '—'} → {fit[-1] if fit else '—'}  \n"
            f"**Validation period:** {val[0] if val else '—'} → {val[-1] if val else '—'}  \n"
            f"**Holdout:** 2023-05-01 → 2023-10-01 (evaluated once)"
        )

    splits = database.query(*queries.churn_cutoff_summary())
    if not splits.empty:
        components.section("Temporal splits")
        show = splits.copy()
        show["churn_rate"] = show["churn_rate"].map(lambda v: formatting.percent_fraction(v))
        components.table(show.rename(columns={
            "split": "Split", "cutoffs": "Cutoffs", "rows": "Rows", "churned": "Churned",
            "churn_rate": "Churn rate", "first_cutoff": "First cutoff",
            "last_cutoff": "Last cutoff"}), height=170)

    # ---- Candidate comparison (validation) ----
    cand = queries.find_table(art["evaluation"], "model", "roc-auc")
    if cand:
        components.section("Candidate models (time-ordered validation)")
        components.table(pd.DataFrame(cand["rows"]), height=230)

    # ---- Holdout metrics + confusion ----
    if hold:
        components.section("Holdout metrics (evaluated once)")
        components.table(pd.DataFrame(hold["rows"]), height=120)

    conf = queries.find_table(art["holdout"], "pred active")
    col3, col4 = st.columns(2, gap="large")
    with col3:
        if conf:
            hh = conf["headers"]
            row_labels = [r[hh[0]] for r in conf["rows"]]
            col_labels = hh[1:]
            z = [[int(r[c]) for c in col_labels] for r in conf["rows"]]
            fig = go.Figure(go.Heatmap(z=z, x=col_labels, y=row_labels, colorscale="Blues",
                                       showscale=False, text=z, texttemplate="%{text}"))
            fig.update_layout(height=300)
            components.chart(fig, height=300, title="Confusion matrix (operating threshold)")
    with col4:
        base = queries.find_table(art["holdout"], "metric", "value")
        if base:
            components.section("Baselines")
            components.table(pd.DataFrame(base["rows"]), height=220)

    # ---- Calibration ----
    cal = queries.find_table(art["evaluation"], "bin", "mean_pred")
    if cal:
        components.section("Calibration (isotonic, fitted on validation)")
        components.table(pd.DataFrame(cal["rows"]), height=140)
        components.insight(
            "The validation ECE is optimistic (the calibrator was fit on the same rows). "
            "The honest out-of-sample ECE is reported in the holdout report."
        )

    # ---- Feature importance ----
    imp = queries.find_table(art["importance"], "feature", "mean")
    if imp:
        headers = imp["headers"]
        rows = [{"feature": r["feature"], "mean": _num(_val(r, headers, "mean"))}
                for r in imp["rows"]]
        df = pd.DataFrame(rows).dropna().sort_values("mean")
        fig = go.Figure(go.Bar(x=df["mean"], y=df["feature"], orientation="h",
                               marker_color="#2563EB"))
        fig.update_xaxes(title_text="drop in ROC-AUC when shuffled")
        components.chart(fig, height=460, title="Permutation importance (global)")
        components.insight(
            "Importance is dominated by <b>tenure_days</b>; all other features are near zero. "
            "This is a synthetic-data artefact, not a causal business signal."
        )

    # ---- Limitations ----
    components.section("Limitations")
    st.markdown(
        "- Target is a **90-day inactivity proxy**, not verified permanent churn.\n"
        "- Positive (inactive) class is the **majority** (~88–92%); accuracy is meaningless.\n"
        "- Discrimination is **weak** (ROC-AUC ~0.60 validation, ~0.66 holdout).\n"
        "- Associations are driven by synthetic structure (e.g. single-purchase customers).\n"
        "- **SHAP was not used**; permutation importance and occlusion are used instead.\n"
        "- Probabilities are **not** validated for real customer decisions."
    )

    with st.expander("Full evaluation report (`reports/MODEL_EVALUATION.md`)"):
        st.markdown(art["evaluation_md"])
    with st.expander("Full holdout report (`reports/HOLDOUT_RESULTS.md`)"):
        st.markdown(art["holdout_md"])
    with st.expander("Full feature-importance report (`reports/MODEL_FEATURE_IMPORTANCE.md`)"):
        st.markdown(art["importance_md"])