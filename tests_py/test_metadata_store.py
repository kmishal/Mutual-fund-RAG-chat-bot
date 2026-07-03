from __future__ import annotations

import json
import sqlite3

import pytest

from backend.storage.metadata_store import MetadataStore, build_metadata_database
from backend.storage.validation import (
    FundRegistryValidationError,
    validate_fund_registry,
)


def load_seed(root_dir):
    return json.loads((root_dir / "config" / "funds.seed.json").read_text("utf8"))


def test_seed_registry_validates_all_tracked_funds(root_dir):
    funds = validate_fund_registry(load_seed(root_dir))

    assert len(funds) == 12


def test_registry_validation_rejects_duplicate_fund_ids(root_dir):
    funds = load_seed(root_dir)
    funds[1]["id"] = funds[0]["id"]

    with pytest.raises(FundRegistryValidationError):
        validate_fund_registry(funds)


def test_registry_validation_rejects_duplicate_source_urls(root_dir):
    funds = load_seed(root_dir)
    funds[1]["sourceUrl"] = funds[0]["sourceUrl"]

    with pytest.raises(FundRegistryValidationError):
        validate_fund_registry(funds)


def test_registry_validation_rejects_non_groww_urls(root_dir):
    funds = load_seed(root_dir)
    funds[0]["sourceUrl"] = "https://example.com/fund"

    with pytest.raises(FundRegistryValidationError):
        validate_fund_registry(funds)


def test_read_only_sqlite_metadata_store_lists_all_funds(root_dir):
    metadata_path = root_dir / "data" / "metadata.sqlite"

    with MetadataStore(str(metadata_path)) as store:
        funds = store.list_funds()

    assert len(funds) == 12
    assert all(fund["aliases"] for fund in funds)


def test_metadata_store_can_resolve_by_id_and_alias(root_dir):
    metadata_path = root_dir / "data" / "metadata.sqlite"

    with MetadataStore(str(metadata_path)) as store:
        by_id = store.get_fund_by_id("dsp-multicap-fund")
        by_alias = store.find_fund_by_alias("DSP Multicap")

    assert by_id["name"] == "DSP Multicap Fund"
    assert by_alias["id"] == "dsp-multicap-fund"


def test_metadata_sqlite_file_can_be_opened_in_read_only_query_mode(tmp_path, root_dir):
    db_path = tmp_path / "metadata.sqlite"
    build_metadata_database(
        seed_path=str(root_dir / "config" / "funds.seed.json"),
        database_path=str(db_path),
    )

    with MetadataStore(str(db_path)) as store:
        assert len(store.list_funds()) == 12
        with pytest.raises(sqlite3.OperationalError):
            store.connection.execute("INSERT INTO funds (id) VALUES ('x')")

