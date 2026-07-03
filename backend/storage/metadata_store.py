from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.config import DEFAULT_METADATA_PATH
from backend.storage.validation import validate_fund_registry


class MetadataStore:
    def __init__(self, database_path: str = DEFAULT_METADATA_PATH):
        self.database_path = database_path
        uri = Path(database_path).resolve().as_uri() + "?mode=ro"
        self.connection = sqlite3.connect(uri, uri=True)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA query_only = ON")

    def list_funds(self) -> List[Dict[str, Any]]:
        rows = self.connection.execute(
            """
            SELECT id, name, source_type AS sourceType, source_url AS sourceUrl, status
            FROM funds
            ORDER BY name ASC
            """
        ).fetchall()
        aliases_by_fund_id = self._aliases_by_fund_id()
        return [
            {
                **dict(row),
                "aliases": aliases_by_fund_id.get(row["id"], []),
            }
            for row in rows
        ]

    def get_fund_by_id(self, fund_id: str) -> Optional[Dict[str, Any]]:
        row = self.connection.execute(
            """
            SELECT id, name, source_type AS sourceType, source_url AS sourceUrl, status
            FROM funds
            WHERE id = ?
            """,
            (fund_id,),
        ).fetchone()

        if row is None:
            return None

        aliases = [
            alias_row["alias"]
            for alias_row in self.connection.execute(
                """
                SELECT alias
                FROM fund_aliases
                WHERE fund_id = ?
                ORDER BY alias ASC
                """,
                (fund_id,),
            ).fetchall()
        ]
        return {**dict(row), "aliases": aliases}

    def find_fund_by_alias(self, alias: str) -> Optional[Dict[str, Any]]:
        normalized = normalize_alias(alias)
        row = self.connection.execute(
            """
            SELECT f.id
            FROM funds f
            LEFT JOIN fund_aliases fa ON fa.fund_id = f.id
            WHERE lower(f.name) = ?
               OR lower(f.id) = ?
               OR lower(fa.alias) = ?
            ORDER BY f.name ASC
            LIMIT 1
            """,
            (normalized, normalized, normalized),
        ).fetchone()
        return self.get_fund_by_id(row["id"]) if row else None

    def close(self) -> None:
        self.connection.close()

    def __enter__(self) -> "MetadataStore":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _aliases_by_fund_id(self) -> Dict[str, List[str]]:
        rows = self.connection.execute(
            """
            SELECT fund_id AS fundId, alias
            FROM fund_aliases
            ORDER BY alias ASC
            """
        ).fetchall()

        aliases_by_fund_id: Dict[str, List[str]] = {}
        for row in rows:
            aliases_by_fund_id.setdefault(row["fundId"], []).append(row["alias"])
        return aliases_by_fund_id


def build_metadata_database(
    seed_path: str = "config/funds.seed.json",
    database_path: str = DEFAULT_METADATA_PATH,
) -> Dict[str, Any]:
    funds = validate_fund_registry(json.loads(Path(seed_path).read_text("utf8")))
    db_path = Path(database_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    connection = sqlite3.connect(str(db_path))
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(
            """
            CREATE TABLE funds (
              id TEXT PRIMARY KEY,
              name TEXT NOT NULL,
              source_type TEXT NOT NULL,
              source_url TEXT NOT NULL UNIQUE,
              status TEXT NOT NULL,
              created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
              updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE fund_aliases (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              fund_id TEXT NOT NULL,
              alias TEXT NOT NULL,
              UNIQUE (fund_id, alias),
              FOREIGN KEY (fund_id) REFERENCES funds(id) ON DELETE CASCADE
            );
            """
        )
        for fund in funds:
            connection.execute(
                """
                INSERT INTO funds (id, name, source_type, source_url, status)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    fund["id"],
                    fund["name"],
                    fund["sourceType"],
                    fund["sourceUrl"],
                    fund["status"],
                ),
            )
            for alias in fund["aliases"]:
                connection.execute(
                    """
                    INSERT INTO fund_aliases (fund_id, alias)
                    VALUES (?, ?)
                    """,
                    (fund["id"], alias),
                )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

    return {"databasePath": str(db_path), "fundCount": len(funds)}


def normalize_alias(value: str) -> str:
    return str(value or "").strip().lower()

