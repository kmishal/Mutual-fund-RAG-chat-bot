from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.config import DEFAULT_METADATA_PATH
from backend.ingestion.chunk_documents import chunk_parsed_document
from backend.ingestion.embeddings import create_embedding_generator
from backend.storage.chroma_vector_store import create_chroma_vector_store
from backend.storage.metadata_store import MetadataStore

DEFAULT_INPUT_DIR = "data/parsed"


def index_parsed_documents(
    *,
    input_dir: str = DEFAULT_INPUT_DIR,
    metadata_path: str = DEFAULT_METADATA_PATH,
    fund_id: Optional[str] = None,
    embedding_generator: Optional[Any] = None,
    vector_store: Optional[Any] = None,
) -> Dict[str, Any]:
    embedding_generator = embedding_generator or create_embedding_generator()
    vector_store = vector_store or create_chroma_vector_store()

    with MetadataStore(metadata_path) as store:
        funds = [
            fund
            for fund in store.list_funds()
            if fund["status"] == "active" and (fund_id is None or fund["id"] == fund_id)
        ]

    results = []
    for fund in funds:
        parsed_path = Path(input_dir) / f"{fund['id']}.json"
        parsed_document = read_parsed_document(parsed_path)

        if parsed_document is None:
            results.append(
                {
                    "fundId": fund["id"],
                    "fundName": fund["name"],
                    "ok": False,
                    "parsedPath": str(parsed_path),
                    "chunkCount": 0,
                    "upserted": 0,
                    "error": "Parsed document not found",
                }
            )
            continue

        chunks = chunk_parsed_document(parsed_document, fund=fund)
        embedded_chunks = embedding_generator.embed_chunks(chunks)
        vector_result = vector_store.replace_fund_chunks(fund["id"], embedded_chunks)
        results.append(
            {
                "fundId": fund["id"],
                "fundName": fund["name"],
                "ok": True,
                "parsedPath": str(parsed_path),
                "chunkCount": len(chunks),
                "upserted": vector_result["upserted"],
                "error": None,
            }
        )

    return {
        "inputDir": input_dir,
        "indexedAt": datetime.now(timezone.utc).isoformat(),
        "results": results,
        "totalFunds": len(results),
        "totalChunks": sum(result["chunkCount"] for result in results),
        "totalUpserted": sum(result["upserted"] for result in results),
    }


def list_parsed_document_paths(input_dir: str = DEFAULT_INPUT_DIR) -> List[str]:
    return sorted(str(path) for path in Path(input_dir).glob("*.json"))


def read_parsed_document(parsed_path: Path) -> Optional[Dict[str, Any]]:
    try:
        return json.loads(parsed_path.read_text("utf8"))
    except FileNotFoundError:
        return None

