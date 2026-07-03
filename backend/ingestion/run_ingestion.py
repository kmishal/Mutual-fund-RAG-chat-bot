from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.config import DEFAULT_METADATA_PATH
from backend.ingestion.fetch_sources import create_approved_source_set, fetch_fund_source
from backend.ingestion.parse_groww_page import parse_groww_page
from backend.storage.metadata_store import MetadataStore

DEFAULT_OUTPUT_DIR = "data/parsed"


def run_source_ingestion(
    *,
    metadata_path: str = DEFAULT_METADATA_PATH,
    output_dir: str = DEFAULT_OUTPUT_DIR,
    fetch_impl: Optional[Any] = None,
    retries: int = 1,
    timeout_ms: int = 15000,
    fund_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    with MetadataStore(metadata_path) as store:
        funds = [
            fund
            for fund in store.list_funds()
            if fund["status"] == "active" and (fund_id is None or fund["id"] == fund_id)
        ]

    approved_source_urls = create_approved_source_set(funds)
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    results = []

    for fund in funds:
        fetch_result = fetch_fund_source(
            fund,
            approved_source_urls=approved_source_urls,
            fetch_impl=fetch_impl,
            retries=retries,
            timeout_ms=timeout_ms,
        )

        if not fetch_result["ok"]:
            results.append(
                {
                    "fundId": fund["id"],
                    "fundName": fund["name"],
                    "sourceUrl": fund["sourceUrl"],
                    "ok": False,
                    "status": fetch_result["status"],
                    "fetchedAt": fetch_result["fetchedAt"],
                    "outputPath": None,
                    "error": fetch_result["error"],
                }
            )
            continue

        parsed_document = parse_groww_page(
            fund=fund, html=fetch_result["html"] or "", fetched_at=fetch_result["fetchedAt"]
        )
        parsed_path = output_path / f"{fund['id']}.json"
        parsed_path.write_text(json.dumps(parsed_document, indent=2) + "\n", "utf8")
        results.append(
            {
                "fundId": fund["id"],
                "fundName": fund["name"],
                "sourceUrl": fund["sourceUrl"],
                "ok": True,
                "status": fetch_result["status"],
                "fetchedAt": fetch_result["fetchedAt"],
                "outputPath": str(parsed_path),
                "error": None,
            }
        )

    return results

