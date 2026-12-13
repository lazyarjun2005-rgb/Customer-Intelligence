# Public Release Checklist

Pre-publication checklist used for the initial release, now published at
**https://github.com/lazyarjun2005-rgb/Customer-Intelligence**. Retain it as a reusable
checklist for future releases.

## A. Decisions required first

- [ ] **Starter-file rights resolved.** The upstream `CustomerLens` repository has **no
      LICENSE**; its files are all-rights-reserved. They are **excluded** from this copy
      (see `docs/PUBLIC_RELEASE_MANIFEST.md`). Keep them excluded, or obtain permission
      before ever re-adding them.
- [ ] **Project licence chosen** (only after the above). Do **not** put a blanket licence
      (e.g. MIT) covering files you do not own. The source-ownership review found no copied
      starter implementation (`docs/PUBLIC_RELEASE_MANIFEST.md` §3), so a licence for the
      shipped code is your call — but verify per `docs/LICENSING_REVIEW.md`.
- [ ] **Dataset terms accepted** for your own use; the data is **not** shipped.

## B. Repository hygiene

- [ ] Git history is the intended fresh history (no inherited commits), and `origin`
      points only to the intended repository.
- [ ] No dataset: `git status` shows no `data/`, `warehouse/`, `*.duckdb`, `*.parquet`.
- [ ] No model binaries: no `models/`, `*.joblib`.
- [ ] No environment/credentials: no `.venv/`, `.env`, `kaggle.json`, `*.pem`.
- [ ] No caches: no `__pycache__/`, `.pytest_cache/`.

## C. Verification commands (run in the release directory)

```bash
# 1) intended history only, expected remote
git log --oneline | head
git remote -v

# 2) nothing sensitive is even present on disk
find . -type f \( -name '*.csv' -o -name '*.parquet' -o -name '*.duckdb*' \
  -o -name '*.joblib' -o -name '*.pem' -o -name '*.key' \) -not -path '*/.git/*'
ls -d data warehouse models .venv ml docs/legacy 2>/dev/null || echo "excluded paths absent"

# 3) install and test (needs unrelated Python deps only)
uv venv .venv && uv pip install -r requirements.txt && uv pip install -e .
python -m pytest                       # data-dependent tests skip without data/

# 4) optional end-to-end (requires a locally obtained dataset)
python -m ci.data.ingestion && python -m ci.pipeline && python -m ci.ml.train
streamlit run app.py
```

Expected test result without a local dataset: **15 passed, 123 skipped, 0 failed**. With
data, warehouse and model artifacts present: **138 passed**.

## D. Content review

- [ ] `README.md` sections present: overview, problem statement, architecture, stack,
      dataset provenance, analytics, ML methodology + honest evaluation, screenshots,
      installation, launch, testing, limitations, attribution/licence.
- [ ] No claim that the model is production-ready (it is explicitly weak).
- [ ] No real customer data anywhere (dataset is synthetic; nothing per-customer shipped).
- [ ] No local usernames, absolute paths, hardware serials or machine specs in shipped docs.
- [ ] `docs/PUBLIC_RELEASE_MANIFEST.md` counts match the tree (`find . -type f` → 89).
- [ ] `docs/LICENSING_REVIEW.md` reflects the shipped tree (starter files excluded).

## E. Publish (executed for the initial release)

**Initial release:** https://github.com/lazyarjun2005-rgb/Customer-Intelligence
(commit `7813693`, 2026-12-13).

- [ ] Create a **new** public repository (do **not** push to the upstream `origin`).
- [ ] `git add` the intended files and commit with a clear message.
- [ ] Add topics/description; attach the recommended screenshots
      (`docs/SCREENSHOT_GUIDE.md`).
- [ ] Confirm the pushed tree equals this release copy (no stray local files).

> The initial release is published. For future changes, use normal commits and pushes;
> never force push or overwrite the remote.
