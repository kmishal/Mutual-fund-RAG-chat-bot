from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.ingestion.fetch_sources import (
    SourceApprovalError,
    fetch_approved_source,
)
from backend.ingestion.parse_groww_page import parse_groww_page
from backend.ingestion.run_ingestion import run_source_ingestion
from backend.storage.metadata_store import build_metadata_database
from tests_py.conftest import MockResponse


def test_fetcher_rejects_urls_outside_approved_registry():
    with pytest.raises(SourceApprovalError):
        fetch_approved_source(
            "https://example.com/fund",
            approved_source_urls={"https://groww.in/mutual-funds/example"},
        )


def test_fetcher_returns_failed_result_instead_of_throwing_on_http_failures():
    result = fetch_approved_source(
        "https://groww.in/mutual-funds/dsp-multicap-fund-direct-growth",
        approved_source_urls={
            "https://groww.in/mutual-funds/dsp-multicap-fund-direct-growth"
        },
        fetch_impl=lambda *_args, **_kwargs: MockResponse(status_code=500),
        retries=0,
    )

    assert result["ok"] is False
    assert result["status"] == 500
    assert result["error"] == "HTTP 500"


def test_groww_parser_returns_normalized_parsed_document_for_fixture(root_dir, dsp_fund):
    html = (root_dir / "tests_py" / "fixtures" / "groww-dsp-multicap.html").read_text(
        "utf8"
    )

    parsed = parse_groww_page(
        fund=dsp_fund, html=html, fetched_at="2026-07-02T00:00:00.000Z"
    )

    assert parsed["fundId"] == "dsp-multicap-fund"
    assert parsed["fields"]["expenseRatio"] == "0.62%"
    assert parsed["fields"]["exitLoad"] == "1% if redeemed within 12 months"
    assert parsed["fields"]["topHoldings"] == "HDFC Bank, ICICI Bank, Reliance Industries"
    assert parsed["textSections"][0]["section"] == "overview"


def test_groww_parser_uses_none_for_unavailable_fields(root_dir, dsp_fund):
    html = (root_dir / "tests_py" / "fixtures" / "groww-missing-fields.html").read_text(
        "utf8"
    )

    parsed = parse_groww_page(
        fund=dsp_fund, html=html, fetched_at="2026-07-02T00:00:00.000Z"
    )

    assert parsed["fields"]["expenseRatio"] is None
    assert parsed["fields"]["exitLoad"] is None


def test_local_ingestion_command_flow_writes_parsed_output_for_successful_fetches(
    tmp_path, root_dir
):
    metadata_path = tmp_path / "metadata.sqlite"
    output_dir = tmp_path / "parsed"
    build_metadata_database(
        seed_path=str(root_dir / "config" / "funds.seed.json"),
        database_path=str(metadata_path),
    )
    html = (root_dir / "tests_py" / "fixtures" / "groww-dsp-multicap.html").read_text(
        "utf8"
    )

    results = run_source_ingestion(
        metadata_path=str(metadata_path),
        output_dir=str(output_dir),
        fund_id="dsp-multicap-fund",
        fetch_impl=lambda *_args, **_kwargs: MockResponse(status_code=200, text=html),
    )

    assert results[0]["ok"] is True
    output_path = Path(results[0]["outputPath"])
    parsed = json.loads(output_path.read_text("utf8"))
    assert parsed["fundId"] == "dsp-multicap-fund"
