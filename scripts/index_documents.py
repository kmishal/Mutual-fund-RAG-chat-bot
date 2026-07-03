#!/usr/bin/env python3
from __future__ import annotations

import argparse

from backend.config import DEFAULT_METADATA_PATH
from backend.ingestion.index_documents import index_parsed_documents


def main() -> int:
    parser = argparse.ArgumentParser(description="Index parsed fund documents into Chroma.")
    parser.add_argument("--metadata-path", default=DEFAULT_METADATA_PATH)
    parser.add_argument("--input-dir", default="data/parsed")
    parser.add_argument("--fund-id", default=None)
    args = parser.parse_args()

    try:
        summary = index_parsed_documents(
            metadata_path=args.metadata_path,
            input_dir=args.input_dir,
            fund_id=args.fund_id,
        )
    except Exception as error:
        print(error)
        return 1

    for result in summary["results"]:
        status = "indexed" if result["ok"] else "skipped"
        detail = (
            f"{result['chunkCount']} chunks, {result['upserted']} upserted"
            if result["ok"]
            else result["error"]
        )
        print(f"{status}: {result['fundId']} ({detail})")

    print(
        "done: "
        f"{summary['totalFunds']} funds, "
        f"{summary['totalChunks']} chunks, "
        f"{summary['totalUpserted']} upserted"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

