from __future__ import annotations

from typing import Any, Dict, Optional, Sequence

from backend.ingestion.embeddings import create_embedding_generator
from backend.rag.context_builder import build_context
from backend.rag.fund_resolver import (
    RESOLUTION_CLARIFICATION,
    RESOLUTION_RESOLVED,
    RESOLUTION_UNSUPPORTED,
    resolve_fund,
)
from backend.storage.chroma_vector_store import create_chroma_vector_store
from backend.storage.metadata_store import MetadataStore

RETRIEVAL_AVAILABLE = "available"
RETRIEVAL_CLARIFICATION = "clarification"
RETRIEVAL_UNSUPPORTED = "unsupported"
RETRIEVAL_UNAVAILABLE = "unavailable"


def retrieve_evidence(
    query: str,
    *,
    selected_fund_id: Optional[str] = None,
    funds: Optional[Sequence[Dict[str, Any]]] = None,
    metadata_store: Optional[Any] = None,
    metadata_path: Optional[str] = None,
    embedding_generator: Optional[Any] = None,
    vector_store: Optional[Any] = None,
    top_k: int = 5,
    max_context_items: int = 5,
) -> Dict[str, Any]:
    active_funds = list(funds) if funds is not None else load_active_funds(
        metadata_store=metadata_store, metadata_path=metadata_path
    )
    resolution = resolve_fund(
        query, active_funds, selected_fund_id=selected_fund_id
    )

    if resolution["status"] == RESOLUTION_CLARIFICATION:
        return {
            "status": RETRIEVAL_CLARIFICATION,
            "resolution": resolution,
            "fund": None,
            "evidence": [],
            "sources": [],
        }

    if resolution["status"] == RESOLUTION_UNSUPPORTED:
        return {
            "status": RETRIEVAL_UNSUPPORTED,
            "resolution": resolution,
            "fund": None,
            "evidence": [],
            "sources": [],
        }

    if resolution["status"] != RESOLUTION_RESOLVED:
        return {
            "status": RETRIEVAL_UNAVAILABLE,
            "resolution": resolution,
            "fund": None,
            "evidence": [],
            "sources": [],
        }

    fund = resolution["fund"]
    embedding_generator = embedding_generator or create_embedding_generator()
    vector_store = vector_store or create_chroma_vector_store()
    query_embedding = embedding_generator.embed_query(query)
    raw_results = vector_store.query(
        query_embedding=query_embedding["embedding"],
        fund_id=fund["id"],
        top_k=top_k,
        where={"status": "active"},
    )
    context = build_context(
        raw_results,
        query=query,
        fund_id=fund["id"],
        max_items=max_context_items,
    )

    if not context["evidence"]:
        return {
            "status": RETRIEVAL_UNAVAILABLE,
            "resolution": resolution,
            "fund": fund,
            "evidence": [],
            "sources": [],
            "queryEmbedding": query_embedding,
        }

    return {
        "status": RETRIEVAL_AVAILABLE,
        "resolution": resolution,
        "fund": fund,
        "evidence": context["evidence"],
        "sources": context["sources"],
        "queryEmbedding": query_embedding,
    }


def load_active_funds(
    *, metadata_store: Optional[Any] = None, metadata_path: Optional[str] = None
) -> Sequence[Dict[str, Any]]:
    if metadata_store is not None:
        return [
            fund for fund in metadata_store.list_funds() if fund.get("status") == "active"
        ]

    store_context = MetadataStore(metadata_path) if metadata_path else MetadataStore()
    with store_context as store:
        return [fund for fund in store.list_funds() if fund.get("status") == "active"]
