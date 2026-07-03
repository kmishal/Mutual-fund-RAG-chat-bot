from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional
from urllib.parse import quote, urljoin

import httpx

from backend.config import (
    DEFAULT_CHROMA_COLLECTION,
    DEFAULT_CHROMA_DATABASE,
    DEFAULT_CHROMA_TENANT,
    load_settings,
)


class ChromaConfigurationError(ValueError):
    pass


class ChromaStoreError(RuntimeError):
    pass


@dataclass(frozen=True)
class ChromaConfig:
    base_url: str
    collection_name: str = DEFAULT_CHROMA_COLLECTION
    tenant: str = DEFAULT_CHROMA_TENANT
    database: str = DEFAULT_CHROMA_DATABASE


def create_chroma_config(env: Optional[Dict[str, str]] = None) -> ChromaConfig:
    settings = load_settings(env)
    return ChromaConfig(
        base_url=settings.chroma_url,
        collection_name=settings.chroma_collection_name,
        tenant=settings.chroma_tenant,
        database=settings.chroma_database,
    )


class ChromaVectorStore:
    def __init__(
        self,
        *,
        config: ChromaConfig,
        fetch_impl: Optional[Any] = None,
        collection_id: Optional[str] = None,
    ):
        if not config.base_url:
            raise ChromaConfigurationError("CHROMA_URL is required")
        self.config = config
        self.fetch_impl = fetch_impl
        self.collection_id = collection_id
        self.collections_base = (
            f"/api/v2/tenants/{quote(config.tenant)}/databases/"
            f"{quote(config.database)}/collections"
        )

    def ensure_collection(self) -> str:
        if self.collection_id:
            return self.collection_id

        collections = self._request_json("GET", self.collections_base)
        existing = next(
            (
                collection
                for collection in collections
                if collection.get("name") == self.config.collection_name
            ),
            None,
        ) if isinstance(collections, list) else None

        if existing:
            self.collection_id = existing.get("id") or existing.get("name") or self.config.collection_name
            return self.collection_id

        created = self._request_json(
            "POST",
            self.collections_base,
            {
                "name": self.config.collection_name,
                "metadata": {"purpose": "mutual_fund_rag_chunks"},
            },
        )
        self.collection_id = created.get("id") or created.get("name") or self.config.collection_name
        return self.collection_id

    def upsert_chunks(self, chunks: List[Dict[str, Any]]) -> Dict[str, int]:
        if not chunks:
            return {"upserted": 0}
        collection_id = self.ensure_collection()
        self._request_json(
            "POST",
            f"{self.collections_base}/{quote(collection_id)}/upsert",
            build_upsert_payload(chunks),
        )
        return {"upserted": len(chunks)}

    def delete_fund_chunks(self, fund_id: str) -> Dict[str, Dict[str, str]]:
        collection_id = self.ensure_collection()
        where = {"fundId": fund_id}
        self._request_json(
            "POST",
            f"{self.collections_base}/{quote(collection_id)}/delete",
            {"where": where},
        )
        return {"deletedWhere": where}

    def replace_fund_chunks(self, fund_id: str, chunks: List[Dict[str, Any]]) -> Dict[str, int]:
        self.delete_fund_chunks(fund_id)
        return self.upsert_chunks(chunks)

    def query(
        self,
        *,
        query_embedding: List[float],
        fund_id: Optional[str],
        top_k: int = 5,
        where: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        collection_id = self.ensure_collection()
        combined_where = {**(where or {})}
        if fund_id:
            combined_where["fundId"] = fund_id
        chroma_where = build_where_filter(combined_where)
        payload = self._request_json(
            "POST",
            f"{self.collections_base}/{quote(collection_id)}/query",
            {
                "query_embeddings": [query_embedding],
                "n_results": top_k,
                "where": chroma_where,
                "include": ["documents", "metadatas", "distances"],
            },
        )
        return normalize_query_result(payload)

    def _request_json(self, method: str, path: str, body: Optional[Dict[str, Any]] = None) -> Any:
        url = urljoin(ensure_trailing_slash(self.config.base_url), path.lstrip("/"))
        if self.fetch_impl is not None:
            response = self.fetch_impl(method, url, json=body)
        else:
            response = httpx.request(
                method,
                url,
                json=body,
                headers={"content-type": "application/json"},
                timeout=60,
            )

        if not response_is_success(response):
            body_text = safe_response_text(response)
            raise ChromaStoreError(
                f"Chroma request failed with HTTP {get_response_status(response)}"
                + (f": {body_text}" if body_text else "")
            )

        if get_response_status(response) == 204:
            return {}
        return response_json(response)


def create_chroma_vector_store(
    *,
    config: Optional[ChromaConfig] = None,
    env: Optional[Dict[str, str]] = None,
    fetch_impl: Optional[Any] = None,
    collection_id: Optional[str] = None,
) -> ChromaVectorStore:
    return ChromaVectorStore(
        config=config or create_chroma_config(env),
        fetch_impl=fetch_impl,
        collection_id=collection_id,
    )


def build_upsert_payload(chunks: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "ids": [chunk["chunkId"] for chunk in chunks],
        "embeddings": [chunk["embedding"] for chunk in chunks],
        "documents": [chunk["text"] for chunk in chunks],
        "metadatas": [build_chroma_metadata(chunk) for chunk in chunks],
    }


def build_where_filter(where: Dict[str, Any]) -> Dict[str, Any]:
    if len(where) <= 1:
        return where
    return {"$and": [{key: value} for key, value in where.items()]}


def build_chroma_metadata(chunk: Dict[str, Any]) -> Dict[str, Any]:
    embedding_metadata = chunk.get("embeddingMetadata") or {}
    return strip_nullish(
        {
            "chunkId": chunk.get("chunkId"),
            "fundId": chunk.get("fundId"),
            "fundName": chunk.get("fundName"),
            "sourceUrl": chunk.get("sourceUrl"),
            "sourceType": chunk.get("sourceType"),
            "status": chunk.get("status"),
            "fetchedAt": chunk.get("fetchedAt"),
            "parserVersion": chunk.get("parserVersion"),
            "chunkType": chunk.get("chunkType"),
            "chunkSubtype": chunk.get("chunkSubtype"),
            "fieldName": chunk.get("fieldName"),
            "sectionName": chunk.get("sectionName"),
            "sequenceNumber": chunk.get("sequenceNumber"),
            "textHash": chunk.get("textHash"),
            "embeddingModel": embedding_metadata.get("embeddingModel"),
            "embeddingDimensions": embedding_metadata.get("embeddingDimensions"),
            "normalized": embedding_metadata.get("normalized"),
            "embeddedAt": embedding_metadata.get("embeddedAt"),
        }
    )


def normalize_query_result(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    ids = (payload.get("ids") or [[]])[0] or []
    documents = (payload.get("documents") or [[]])[0] or []
    metadatas = (payload.get("metadatas") or [[]])[0] or []
    distances = (payload.get("distances") or [[]])[0] or []
    results = []
    for index, chunk_id in enumerate(ids):
        distance = distances[index] if index < len(distances) else None
        results.append(
            {
                "id": chunk_id,
                "chunkId": chunk_id,
                "text": documents[index] if index < len(documents) else None,
                "metadata": metadatas[index] if index < len(metadatas) else {},
                "distance": distance,
                "score": 1 / (1 + distance) if isinstance(distance, (int, float)) else None,
            }
        )
    return results


def strip_nullish(value: Dict[str, Any]) -> Dict[str, Any]:
    return {key: entry for key, entry in value.items() if entry is not None}


def ensure_trailing_slash(value: str) -> str:
    return value if value.endswith("/") else f"{value}/"


def response_is_success(response: Any) -> bool:
    if hasattr(response, "is_success"):
        return bool(response.is_success)
    status = get_response_status(response)
    return 200 <= status < 300


def get_response_status(response: Any) -> int:
    return int(getattr(response, "status_code", getattr(response, "status", 0)))


def response_json(response: Any) -> Any:
    value = getattr(response, "json")
    return value() if callable(value) else value


def safe_response_text(response: Any) -> str:
    text = getattr(response, "text", "")
    return text() if callable(text) else str(text or "")
