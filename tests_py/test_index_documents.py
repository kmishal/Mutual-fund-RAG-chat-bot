from __future__ import annotations

import json

from backend.ingestion.index_documents import index_parsed_documents
from backend.storage.metadata_store import build_metadata_database


def test_indexer_chunks_embeds_and_replaces_vectors_for_parsed_documents(
    tmp_path, root_dir, dsp_fund
):
    metadata_path = tmp_path / "metadata.sqlite"
    parsed_dir = tmp_path / "parsed"
    parsed_dir.mkdir()
    build_metadata_database(
        seed_path=str(root_dir / "config" / "funds.seed.json"),
        database_path=str(metadata_path),
    )
    parsed_doc = {
        "fundId": dsp_fund["id"],
        "fundName": dsp_fund["name"],
        "sourceUrl": dsp_fund["sourceUrl"],
        "fetchedAt": "2026-07-02T00:00:00.000Z",
        "fields": {
            "category": "Equity",
            "riskLevel": None,
            "nav": "Rs 14.25",
            "expenseRatio": None,
            "exitLoad": None,
            "fundManager": None,
            "benchmark": None,
            "taxCategory": None,
            "lockInRules": None,
            "topHoldings": None,
            "schemeDetails": None,
        },
        "textSections": [],
    }
    (parsed_dir / "dsp-multicap-fund.json").write_text(
        json.dumps(parsed_doc), "utf8"
    )

    class EmbeddingGenerator:
        def embed_chunks(self, chunks):
            return [
                {
                    **chunk,
                    "embedding": [1, 2, 3],
                    "embeddingMetadata": {
                        "embeddingModel": "test",
                        "embeddingDimensions": 3,
                        "normalized": True,
                        "embeddedAt": "2026-07-02T00:00:00.000Z",
                    },
                }
                for chunk in chunks
            ]

    replacements = []

    class VectorStore:
        def replace_fund_chunks(self, fund_id, chunks):
            replacements.append({"fundId": fund_id, "chunks": chunks})
            return {"upserted": len(chunks)}

    summary = index_parsed_documents(
        metadata_path=str(metadata_path),
        input_dir=str(parsed_dir),
        fund_id="dsp-multicap-fund",
        embedding_generator=EmbeddingGenerator(),
        vector_store=VectorStore(),
    )

    assert summary["totalFunds"] == 1
    assert summary["totalChunks"] == 2
    assert replacements[0]["fundId"] == "dsp-multicap-fund"
    assert all("embedding" in chunk for chunk in replacements[0]["chunks"])

