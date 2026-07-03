#!/usr/bin/env python3
from __future__ import annotations

import argparse

from backend.config import DEFAULT_METADATA_PATH
from backend.ingestion.run_ingestion import run_source_ingestion


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch and parse approved fund sources.")
    parser.add_argument("--fund-id", default=None)
    parser.add_argument("--output-dir", default="data/parsed")
    parser.add_argument("--timeout-ms", type=int, default=15000)
    parser.add_argument("--retries", type=int, default=1)
    parser.add_argument("--metadata-path", default=DEFAULT_METADATA_PATH)
    args = parser.parse_args()

    results = run_source_ingestion(
        metadata_path=args.metadata_path,
        output_dir=args.output_dir,
        fund_id=args.fund_id,
        timeout_ms=args.timeout_ms,
        retries=args.retries,
    )

    for result in results:
        if result["ok"]:
            print(f"Parsed source for {result['fundId']}: {result['outputPath']}")
        else:
            print(f"Failed to fetch {result['fundId']}: {result['error']}")

    return 1 if any(not result["ok"] for result in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())

