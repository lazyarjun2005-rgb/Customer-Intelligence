"""Ingestion integrity tests: the raw files must be exactly as recorded."""
from __future__ import annotations

import pytest

from ci.config import RAW_DIR, SOURCE_FILES
from ci.data.ingestion import git_blob_sha_of, sha256_of


def test_all_files_present():
    present = [s.filename for s in SOURCE_FILES.values()
               if (RAW_DIR / s.filename).exists()]
    if not present:
        pytest.skip("raw data absent -- run: python -m ci.data.ingestion")
    missing = [s.filename for s in SOURCE_FILES.values()
               if not (RAW_DIR / s.filename).exists()]
    assert not missing, f"missing raw files: {missing}"


def test_git_blob_hashes_match_source(manifest):
    """Local bytes must match the git blob SHA recorded by the source repo."""
    for spec in SOURCE_FILES.values():
        path = RAW_DIR / spec.filename
        actual = git_blob_sha_of(path)
        assert actual == spec.git_blob_sha, (
            f"{spec.filename}: git blob {actual} != expected {spec.git_blob_sha}"
        )


def test_sha256_matches_manifest(manifest):
    by_name = {t["table"]: t for t in manifest["tables"]}
    for name, spec in SOURCE_FILES.items():
        path = RAW_DIR / spec.filename
        assert sha256_of(path) == by_name[name]["sha256"]


def test_sizes_match_manifest(manifest):
    by_name = {t["table"]: t for t in manifest["tables"]}
    for name, spec in SOURCE_FILES.items():
        assert (RAW_DIR / spec.filename).stat().st_size == by_name[name]["size_bytes"]


def test_manifest_records_licence_note(manifest):
    assert "licence_note" in manifest
    assert manifest["source_repo"] == "marcelFRO/ecommerce-analytics"
