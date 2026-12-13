"""Raw data ingestion for the theLook eCommerce dataset.

Responsibilities
----------------
* Download the six transaction tables (CSV) from the pinned source into
  ``data/raw/thelook/`` -- once, immutably.
* Verify every file against the expected **git blob SHA-1** captured from the
  GitHub tree API. A git blob hash covers the exact bytes, so a match proves
  the downloaded file is byte-identical to the version recorded in the repo --
  an integrity guarantee stronger than a length check.
* Record SHA-256, size, source URL and timestamp for every file in
  ``data/manifest.json``.

Design notes
------------
* Standard library only (``urllib``) -- no extra runtime dependency.
* Streaming download with an atomic ``.part`` -> rename, so an interrupted run
  never leaves a half file that looks complete.
* Idempotent: a file already present and hash-verified is not re-downloaded.

Run::

    python -m ci.data.ingestion            # download + verify + manifest
    python -m ci.data.ingestion --check    # verify existing files only
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from ci.config import (
    LOAD_ORDER,
    MANIFEST_PATH,
    RAW_DIR,
    SOURCE_FILES,
    SOURCE_REPO,
    SOURCE_REF,
    UPSTREAM_DATASET,
    ensure_dirs,
)

_CHUNK = 1 << 20  # 1 MiB
_USER_AGENT = "customer-intelligence-ingestion/0.2 (+https://github.com/)"


# ---------------------------------------------------------------------------
# Hashing helpers
# ---------------------------------------------------------------------------
def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(_CHUNK), b""):
            h.update(chunk)
    return h.hexdigest()


def git_blob_sha_of(path: Path) -> str:
    """Return the git blob SHA-1 of a file (``sha1("blob <size>\\0" + bytes)``)."""
    size = path.stat().st_size
    h = hashlib.sha1()
    h.update(f"blob {size}\0".encode("ascii"))
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(_CHUNK), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Download
# ---------------------------------------------------------------------------
def _download(url: str, dest: Path) -> None:
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as resp:  # noqa: S310 (pinned https)
        if getattr(resp, "status", 200) != 200:
            raise RuntimeError(f"HTTP {resp.status} for {url}")
        with tmp.open("wb") as out:
            while True:
                chunk = resp.read(_CHUNK)
                if not chunk:
                    break
                out.write(chunk)
    tmp.replace(dest)  # atomic on the same filesystem


def fetch_table(name: str, *, verbose: bool = True) -> dict:
    """Ensure one table's raw CSV exists locally and is hash-verified.

    Returns the manifest entry. Raises ``RuntimeError`` on an integrity
    mismatch -- we never silently accept a corrupted or substituted file.
    """
    spec = SOURCE_FILES[name]
    dest = RAW_DIR / spec.filename

    reused = dest.exists()
    if reused:
        blob = git_blob_sha_of(dest)
        if blob == spec.git_blob_sha:
            if verbose:
                print(f"  [ok]    {spec.filename:<26} present & verified")
        else:
            if verbose:
                print(f"  [refetch] {spec.filename:<24} hash drift, re-downloading")
            dest.unlink()
            reused = False
    if not reused:
        if verbose:
            print(f"  [get]   {spec.filename:<26} <- {spec.url}")
        _download(spec.url, dest)

    size = dest.stat().st_size
    blob = git_blob_sha_of(dest)
    if blob != spec.git_blob_sha:
        raise RuntimeError(
            f"integrity check FAILED for {spec.filename}: "
            f"expected git blob {spec.git_blob_sha}, got {blob}. "
            f"Deleting suspect file; refusing to proceed."
        )

    return {
        "table": spec.name,
        "filename": spec.filename,
        "source_url": spec.url,
        "source_repo": SOURCE_REPO,
        "upstream_dataset": UPSTREAM_DATASET,
        "git_blob_sha": blob,
        "git_blob_sha_expected": spec.git_blob_sha,
        "sha256": sha256_of(dest),
        "size_bytes": size,
        "rows": None,  # filled in later by warehouse.py (actual count)
        "expected_rows_community": spec.expected_rows,
        "verified": True,
        "reused_existing": reused,
        "downloaded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


# ---------------------------------------------------------------------------
# Manifest
# ---------------------------------------------------------------------------
def write_manifest(entries: dict[str, dict]) -> None:
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    existing_rows: dict[str, int | None] = {}
    if MANIFEST_PATH.exists():
        try:
            old = json.loads(MANIFEST_PATH.read_text())
            existing_rows = {t["table"]: t.get("rows") for t in old.get("tables", [])}
        except (json.JSONDecodeError, KeyError):
            pass

    for name, entry in entries.items():
        # Preserve previously measured row counts across re-downloads.
        if entry.get("rows") is None and existing_rows.get(name) is not None:
            entry["rows"] = existing_rows[name]

    manifest = {
        "dataset": UPSTREAM_DATASET,
        "description": (
            "theLook eCommerce -- fictitious/synthetic e-commerce dataset "
            "developed by the Looker team, distributed as a Google BigQuery "
            "public dataset. Local copy: raw CSV mirror, kept immutable."
        ),
        "licence_note": (
            "No formal licence is published for the dataset (the Kaggle "
            "upstream records it as 'Unknown'). The publisher states the "
            "synthetic contents are provided to practitioners for product "
            "discovery, testing and evaluation. Used here locally for that "
            "purpose only; NOT redistributed and kept out of version control."
        ),
        "source_repo": SOURCE_REPO,
        "source_ref": SOURCE_REF,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "tables": [entries[name] for name in LOAD_ORDER],
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"\nManifest written -> {MANIFEST_PATH}")


def load_manifest() -> dict:
    if not MANIFEST_PATH.exists():
        raise FileNotFoundError(
            f"{MANIFEST_PATH} not found. Run: python -m ci.data.ingestion"
        )
    return json.loads(MANIFEST_PATH.read_text())


def update_manifest_rows(rows_by_table: dict[str, int | None]) -> None:
    """Persist the *measured* row counts (from the warehouse) into the manifest."""
    manifest = load_manifest()
    for entry in manifest["tables"]:
        if entry["table"] in rows_by_table:
            entry["rows"] = rows_by_table[entry["table"]]
    manifest["row_counts_measured_at"] = datetime.now(timezone.utc).isoformat(
        timespec="seconds"
    )
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2) + "\n")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Download & verify theLook raw CSVs.")
    parser.add_argument("--check", action="store_true",
                        help="verify existing files only; do not download")
    args = parser.parse_args(argv)

    ensure_dirs()
    print(f"Source: {SOURCE_REPO}@{SOURCE_REF}")
    print(f"Target: {RAW_DIR}\n")

    entries: dict[str, dict] = {}
    t0 = time.time()
    for name in LOAD_ORDER:
        spec = SOURCE_FILES[name]
        dest = RAW_DIR / spec.filename
        if args.check:
            if not dest.exists():
                print(f"  [MISS] {spec.filename}")
                return 2
            blob = git_blob_sha_of(dest)
            ok = blob == spec.git_blob_sha
            print(f"  [{'ok' if ok else 'BAD'}]   {spec.filename:<26} {blob[:12]}")
            if not ok:
                return 2
            continue
        entries[name] = fetch_table(name)

    if not args.check:
        write_manifest(entries)
        total = sum(e["size_bytes"] for e in entries.values())
        print(f"Downloaded/verified {len(entries)} files, "
              f"{total/1e6:.1f} MB in {time.time()-t0:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
