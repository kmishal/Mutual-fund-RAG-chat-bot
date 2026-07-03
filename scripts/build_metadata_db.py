#!/usr/bin/env python3
from __future__ import annotations

import argparse

from backend.storage.metadata_store import build_metadata_database


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the read-only metadata SQLite DB.")
    parser.add_argument("--seed-path", default="config/funds.seed.json")
    parser.add_argument("--database-path", default="data/metadata.sqlite")
    args = parser.parse_args()

    result = build_metadata_database(
        seed_path=args.seed_path, database_path=args.database_path
    )
    print(f"Created {result['databasePath']} with {result['fundCount']} funds.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

