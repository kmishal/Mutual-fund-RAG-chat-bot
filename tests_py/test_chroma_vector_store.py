from __future__ import annotations

from backend.storage.chroma_vector_store import ChromaConfig, create_chroma_vector_store
from tests_py.conftest import MockResponse


V2_COLLECTIONS_BASE = (
    "/api/v2/tenants/default_tenant/databases/default_database/collections"
)


def create_embedded_chunk(**overrides):
    chunk = {
        "chunkId": "dsp-multicap-fund_field_nav",
        "fundId": "dsp-multicap-fund",
        "fundName": "DSP Multicap Fund",
        "sourceUrl": "https://groww.in/mutual-funds/dsp-multicap-fund-direct-growth",
        "sourceType": "groww",
        "status": "active",
        "fetchedAt": "2026-07-02T00:00:00.000Z",
        "parserVersion": "groww-parser-v1",
        "chunkType": "field",
        "chunkSubtype": None,
        "fieldName": "nav",
        "sectionName": None,
        "sequenceNumber": 1,
        "textHash": "hash-1",
        "text": "Fund: DSP Multicap Fund\nField: NAV\nValue: Rs 14.25\nSource: Groww",
        "embedding": [1, 2, 3],
        "embeddingMetadata": {
            "embeddingModel": "BAAI/bge-base-en-v1.5",
            "embeddingDimensions": 3,
            "normalized": True,
            "embeddedAt": "2026-07-02T00:00:00.000Z",
        },
    }
    chunk.update(overrides)
    return chunk


def test_chroma_store_creates_collection_deletes_fund_chunks_and_upserts_vectors():
    requests = []

    def fetch_impl(method, url, json=None):
        requests.append({"method": method, "url": url, "body": json})
        if method == "GET":
            return MockResponse(status_code=200, payload=[])
        if url.endswith(V2_COLLECTIONS_BASE):
            return MockResponse(
                status_code=200,
                payload={"id": "collection-1", "name": "mutual_fund_chunks"},
            )
        return MockResponse(status_code=200, payload={})

    store = create_chroma_vector_store(
        config=ChromaConfig(base_url="https://chroma.example.test"),
        fetch_impl=fetch_impl,
    )

    result = store.replace_fund_chunks(
        "dsp-multicap-fund", [create_embedded_chunk()]
    )

    assert result["upserted"] == 1
    assert requests[0]["method"] == "GET"
    assert requests[1]["url"].endswith(V2_COLLECTIONS_BASE)
    assert requests[2]["body"]["where"]["fundId"] == "dsp-multicap-fund"
    assert requests[3]["body"]["ids"][0] == "dsp-multicap-fund_field_nav"
    assert requests[3]["body"]["embeddings"][0] == [1, 2, 3]
    assert requests[3]["body"]["metadatas"][0]["fundId"] == "dsp-multicap-fund"
    assert requests[3]["body"]["metadatas"][0]["fieldName"] == "nav"
    assert (
        requests[3]["body"]["metadatas"][0]["embeddingModel"]
        == "BAAI/bge-base-en-v1.5"
    )


def test_chroma_query_applies_fund_metadata_filter_and_normalizes_results():
    requests = []

    def fetch_impl(method, url, json=None):
        requests.append({"method": method, "url": url, "body": json})
        if method == "GET":
            return MockResponse(
                status_code=200,
                payload=[{"id": "collection-1", "name": "mutual_fund_chunks"}],
            )
        return MockResponse(
            status_code=200,
            payload={
                "ids": [["chunk-1"]],
                "documents": [["Fund: DSP Multicap Fund\nField: NAV\nValue: Rs 14.25"]],
                "metadatas": [[{"fundId": "dsp-multicap-fund", "fieldName": "nav"}]],
                "distances": [[0.25]],
            },
        )

    store = create_chroma_vector_store(
        config=ChromaConfig(base_url="https://chroma.example.test"),
        fetch_impl=fetch_impl,
    )

    results = store.query(
        query_embedding=[1, 2, 3],
        fund_id="dsp-multicap-fund",
        top_k=3,
        where={"status": "active"},
    )

    query_request = requests[-1]
    assert query_request["body"]["where"] == {
        "$and": [{"status": "active"}, {"fundId": "dsp-multicap-fund"}]
    }
    assert query_request["body"]["n_results"] == 3
    assert results == [
        {
            "id": "chunk-1",
            "chunkId": "chunk-1",
            "text": "Fund: DSP Multicap Fund\nField: NAV\nValue: Rs 14.25",
            "metadata": {"fundId": "dsp-multicap-fund", "fieldName": "nav"},
            "distance": 0.25,
            "score": 0.8,
        }
    ]
