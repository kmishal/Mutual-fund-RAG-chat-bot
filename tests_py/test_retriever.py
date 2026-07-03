from __future__ import annotations

from backend.rag.retriever import retrieve_evidence
from backend.storage.metadata_store import MetadataStore


def load_funds(root_dir):
    with MetadataStore(str(root_dir / "data" / "metadata.sqlite")) as store:
        return store.list_funds()


class FakeEmbeddingGenerator:
    def __init__(self):
        self.queries = []

    def embed_query(self, query):
        self.queries.append(query)
        return {
            "text": query,
            "embedding": [1, 2, 3],
            "embeddingModel": "test",
            "embeddingDimensions": 3,
            "normalized": True,
        }


class FakeVectorStore:
    def __init__(self, results=None):
        self.results = results or []
        self.queries = []

    def query(self, *, query_embedding, fund_id, top_k=5, where=None):
        self.queries.append(
            {
                "queryEmbedding": query_embedding,
                "fundId": fund_id,
                "topK": top_k,
                "where": where,
            }
        )
        return self.results


def chroma_result(chunk_id, fund_id="dsp-multicap-fund"):
    return {
        "id": chunk_id,
        "chunkId": chunk_id,
        "text": "Fund: DSP Multicap Fund\nField: NAV\nValue: Rs 14.25",
        "score": 0.8,
        "distance": 0.25,
        "metadata": {
            "fundId": fund_id,
            "fundName": "DSP Multicap Fund",
            "sourceUrl": "https://groww.in/mutual-funds/dsp-multicap-fund-direct-growth",
            "sourceType": "groww",
            "fetchedAt": "2026-07-02T00:00:00.000Z",
            "chunkType": "field",
            "fieldName": "nav",
        },
    }


def test_retriever_queries_chroma_with_resolved_fund_filter(root_dir):
    embedding_generator = FakeEmbeddingGenerator()
    vector_store = FakeVectorStore(results=[chroma_result("chunk-1")])

    result = retrieve_evidence(
        "What is the NAV of DSP Multicap?",
        funds=load_funds(root_dir),
        embedding_generator=embedding_generator,
        vector_store=vector_store,
        top_k=3,
    )

    assert result["status"] == "available"
    assert result["fund"]["id"] == "dsp-multicap-fund"
    assert embedding_generator.queries == ["What is the NAV of DSP Multicap?"]
    assert vector_store.queries == [
        {
            "queryEmbedding": [1, 2, 3],
            "fundId": "dsp-multicap-fund",
            "topK": 3,
            "where": {"status": "active"},
        }
    ]
    assert result["evidence"][0]["fundId"] == "dsp-multicap-fund"
    assert result["sources"][0]["url"].startswith("https://groww.in/")


def test_retriever_does_not_search_chroma_for_unsupported_funds(root_dir):
    embedding_generator = FakeEmbeddingGenerator()
    vector_store = FakeVectorStore()

    result = retrieve_evidence(
        "What is the expense ratio of Axis Bluechip Fund?",
        funds=load_funds(root_dir),
        embedding_generator=embedding_generator,
        vector_store=vector_store,
    )

    assert result["status"] == "unsupported"
    assert embedding_generator.queries == []
    assert vector_store.queries == []


def test_retriever_returns_clarification_without_searching_chroma(root_dir):
    embedding_generator = FakeEmbeddingGenerator()
    vector_store = FakeVectorStore()

    result = retrieve_evidence(
        "What is the risk level of the small cap fund?",
        funds=load_funds(root_dir),
        embedding_generator=embedding_generator,
        vector_store=vector_store,
    )

    assert result["status"] == "clarification"
    assert len(result["resolution"]["options"]) == 2
    assert embedding_generator.queries == []
    assert vector_store.queries == []


def test_retriever_filters_out_wrong_fund_chunks_from_context(root_dir):
    embedding_generator = FakeEmbeddingGenerator()
    vector_store = FakeVectorStore(
        results=[
            chroma_result("wrong-fund", fund_id="other-fund"),
            chroma_result("right-fund", fund_id="dsp-multicap-fund"),
        ]
    )

    result = retrieve_evidence(
        "What is the NAV of DSP Multicap?",
        funds=load_funds(root_dir),
        embedding_generator=embedding_generator,
        vector_store=vector_store,
    )

    assert result["status"] == "available"
    assert [item["chunkId"] for item in result["evidence"]] == ["right-fund"]


def test_retriever_returns_unavailable_when_no_evidence_exists(root_dir):
    embedding_generator = FakeEmbeddingGenerator()
    vector_store = FakeVectorStore(results=[])

    result = retrieve_evidence(
        "What is the NAV of DSP Multicap?",
        funds=load_funds(root_dir),
        embedding_generator=embedding_generator,
        vector_store=vector_store,
    )

    assert result["status"] == "unavailable"
    assert result["fund"]["id"] == "dsp-multicap-fund"
    assert result["evidence"] == []
    assert vector_store.queries[0]["fundId"] == "dsp-multicap-fund"

