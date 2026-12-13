# Licensing Review

**Purpose:** establish the ownership/licensing status of every file that would be
published, so a public release can be made without violating dataset or source-code
rights. **This is an audit — no licence has been added to the project.**

> ⚠️ **Licensing status.** The starter repository publishes **no LICENSE**, and the
> dataset has **no formal licence**. Absence of a licence means *all rights reserved*
> by default — it is **not** permission to redistribute. The starter files are excluded
> from this public copy; no project licence has been chosen.

> **Public-release status:** this copy applies **option 2** — the three starter files are
> **excluded** (see `docs/PUBLIC_RELEASE_MANIFEST.md`). The dataset and model binaries are
> not shipped either. The analysis below documents why; references to the private working
> tree are historical.

---

## 1. File classification

| Class | Files | Status |
|---|---|---|
| **A. Original starter code** | `ml/churn_segmentation.py`; `docs/legacy/README.starter.md`; `docs/legacy/requirements.starter.txt` (original `requirements.txt` preserved) | Third-party authorship — **redistribution unclear / no licence** |
| **B. Newly written project code** | `app.py`, `src/ci/**`, `tests/**`, `pyproject.toml`, `.gitignore`, `.streamlit/config.toml`, `README.md`, and the project docs/reports written here | Authored in this project |
| **C. Third-party code (vendored)** | *none* — no third-party source is copied into the repo; all libraries are pip dependencies | n/a |
| **D. Dataset files & generated artifacts** | Raw CSVs, Parquet, `warehouse/*.duckdb`, `models/*` (**all gitignored**); `data/manifest.json` (hashes/metadata only); generated docs (`docs/dataset_schema.md`, `docs/data_quality_report.md`, `reports/*.md`) | Dataset itself: **not redistributed**. Aggregate report metrics: derived output |
| **E. Unknown / unclear** | theLook dataset; the starter repository | Requires verification/permission |

---

## 2. Dataset provenance & licensing uncertainty

- **Dataset:** *theLook eCommerce* — a **fictitious, fully synthetic** dataset developed
  by the **Looker** team, distributed as a Google BigQuery public dataset
  (`bigquery-public-data.thelook_ecommerce`).
- **Local mirror:** `marcelFRO/ecommerce-analytics` (`data/raw/`), which preserves the
  removed `recruit41/ecommerce-dataset` CSV mirror. The mirror repository is MIT-licensed
  — **but a repository licence covers the repo author's code, not a third-party dataset
  they redistribute.**
- **Published licence:** the Kaggle upstream records the dataset licence as
  **"Unknown"**; no formal SPDX licence was found for the BigQuery dataset. The publisher
  states the synthetic contents are *"provided to industry practitioners for the purpose
  of product discovery, testing, and evaluation."*
- **Conclusion:** usage for local testing/evaluation is what the publisher states; the
  **right to redistribute the dataset is unclear**, so the data is **never committed or
  uploaded** here (gitignored) and must remain local.

## 3. Original starter repository & missing licence

- **Repository:** `github.com/Pratham-Khare/CustomerLens` (2 commits, no releases, no forks).
- **Licence:** **none** — there is **no LICENSE/COPYING file**. Under default copyright,
  **no redistribution rights are granted.** A MIT badge on a *different* mirror does not
  apply to this repository.
- **Provenance note:** the starter README was originally credited to *"Adele"* (with a
  Streamlit demo link) and was edited to *"Pratham and Ansh"*. The lineage is unclear, so
  attribution alone must **not** be treated as permission.
- **Impact:** the three starter files (README, requirements, `ml/churn_segmentation.py`)
  cannot be safely redistributed without the author's permission.

## 4. Original files that should NOT be redistributed without permission

| File | Why |
|---|---|
| `ml/churn_segmentation.py` | The starter author's code (tracked). Redistribution rights not granted. |
| `docs/legacy/README.starter.md` | A verbatim copy of the starter README. |
| `docs/legacy/requirements.starter.txt` | Copy of the starter `requirements.txt` (minor, but same source). |
| `README.md` (prose) | Contains an attribution to the starter; the *rewritten* text is ours, but it references the above. |

## 5. Third-party dependencies & licences

All runtime/dev dependencies are permissively licensed. Licences below are read from the
installed package metadata (`importlib.metadata`).

| Package | Version | Licence |
|---|---|---|
| duckdb | 1.5.6 | MIT |
| pandas | 3.1.2 | BSD-3-Clause |
| numpy | 2.5.5 | BSD-3-Clause (with 0BSD/MIT/Zlib/CC0 components) |
| pyarrow | 26.0.1 | Apache-2.0 |
| scikit-learn | 1.10.0 | BSD-3-Clause |
| scipy | 1.18.1 | BSD-3-Clause |
| joblib | 1.6.0 | BSD-3-Clause |
| threadpoolctl | 3.8.0 | BSD-3-Clause |
| streamlit | 1.68.0 | Apache-2.0 |
| plotly | 7.2.0 | MIT |
| altair | 6.4.0 | BSD-3-Clause |
| pydeck | 0.9.4 | Apache-2.0 |
| protobuf | 7.37.0 | BSD-3-Clause |
| pillow | 13.0.0 | MIT-CMU (HPND) |
| watchdog | 7.1.1 | Apache-2.0 |
| pytest | 9.2.0 | MIT |

These are dependencies (not vendored code); keeping their licence texts is good practice
if a `NOTICE`/`THIRD_PARTY` file is published, but they do **not** restrict this repo's
own code under a permissive project licence — once the §3/§6 issues are resolved.

## 6. What can safely be considered for release

**Owned by this project (safe to release, subject to the decision below):**
`app.py`, `src/ci/**`, `tests/**`, `pyproject.toml`, `.gitignore`, `.streamlit/config.toml`,
and the newly written docs in `docs/` (`ANALYTICS_METHODOLOGY`, `CHURN_LABEL_DEFINITION`,
`FEATURE_DICTIONARY`, `DATA_DICTIONARY`, `MODEL_DATA_AUDIT`, `DASHBOARD_GUIDE`,
`PROJECT_OVERVIEW`, `FINAL_QA_REPORT`, `LICENSING_REVIEW`, `SCREENSHOT_GUIDE`,
`REPRODUCIBILITY`, `PUBLIC_RELEASE_MANIFEST`, `PUBLIC_RELEASE_CHECKLIST`), plus
`reports/*.md`. Historical internal working documents (`INITIAL_AUDIT`,
`PORTFOLIO_READINESS_REPORT`) are **not included** in the public copy: they contain local
environment details and describe the private working repository.

**Also releasable (derived, no dataset rows):** `data/manifest.json` (hashes, sizes,
row counts and a licence note — **no personal data**) and the generated
`docs/dataset_schema.md` / `docs/data_quality_report.md` (schema and quality summaries
of a synthetic dataset).

**Not cleared for release without permission/decision:** `ml/churn_segmentation.py`,
`docs/legacy/README.starter.md`, `docs/legacy/requirements.starter.txt`.

**Never release:** the dataset itself (raw/Parquet/DuckDB), trained model binaries, and
`.venv`.

## 7. Licensing options (option 2 applied here)

1. **Obtain permission** from the starter author (Pratham Khare) for the three starter
   files, and keep them with clear attribution.
2. **Exclude** the starter files from the public repository (remove `docs/legacy/*` and
   move `ml/churn_segmentation.py` out of the published tree), shipping only §6 "owned"
   files. *(This is the option applied in the public release copy.)*
3. **Keep the repository private** until 1 or 2 is resolved.

**Do not add an MIT (or any) project licence** until the ownership of every included
file — in particular the starter files and any dataset-derived artefacts — has been
established. The dependency licences in §5 are permissive and are not a blocker.

## 8. Recommended published-tree contents (if option 2 is chosen)

```
app.py  pyproject.toml  requirements.txt  .gitignore  .streamlit/config.toml
src/ci/**  tests/**  docs/<public docs>  reports/**
```
(with `ml/churn_segmentation.py` and `docs/legacy/**` removed or replaced by a
short attribution note that does not reproduce the original text).
`data/manifest.json` is regenerated by the pipeline from the locally obtained dataset and
is **not** shipped.
