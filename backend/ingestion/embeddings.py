from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional

import httpx

from backend.config import (
    DEFAULT_BGE_DIMENSIONS,
    DEFAULT_BGE_MODEL,
    DEFAULT_BGE_NORMALIZE,
    DEFAULT_BGE_QUERY_INSTRUCTION,
    load_settings,
)


class EmbeddingConfigurationError(ValueError):
    pass


class EmbeddingProviderError(RuntimeError):
    pass


@dataclass(frozen=True)
class EmbeddingConfig:
    model: str = DEFAULT_BGE_MODEL
    dimensions: int = DEFAULT_BGE_DIMENSIONS
    normalize: bool = DEFAULT_BGE_NORMALIZE
    query_instruction: str = DEFAULT_BGE_QUERY_INSTRUCTION
    endpoint: str = ""
    api_key: str = ""


def create_embedding_config(env: Optional[Mapping[str, str]] = None) -> EmbeddingConfig:
    settings = load_settings(env)
    return EmbeddingConfig(
        model=settings.bge_embedding_model,
        dimensions=settings.bge_embedding_dimensions,
        normalize=settings.bge_normalize_embeddings,
        query_instruction=settings.bge_query_instruction,
        endpoint=settings.bge_embedding_endpoint,
        api_key=settings.bge_embedding_api_key,
    )


class SentenceTransformerEmbeddingProvider:
    def __init__(self, config: EmbeddingConfig):
        self.config = config
        self._model = None

    @property
    def model(self) -> Any:
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self.config.model)
        return self._model

    def embed_texts(self, texts: List[str], options: Optional[Dict[str, Any]] = None) -> List[List[float]]:
        embeddings = self.model.encode(
            texts,
            normalize_embeddings=self.config.normalize,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        results = embeddings.tolist()
        validate_embeddings(
            results, expected_count=len(texts), dimensions=self.config.dimensions
        )
        return results


class HttpEmbeddingProvider:
    def __init__(
        self,
        *,
        endpoint: str,
        model: str,
        dimensions: int,
        normalize: bool,
        api_key: str = "",
        fetch_impl: Optional[Any] = None,
    ):
        if not endpoint:
            raise EmbeddingConfigurationError("Embedding endpoint is required")
        self.endpoint = endpoint
        self.model = model
        self.dimensions = dimensions
        self.normalize = normalize
        self.api_key = api_key
        self.fetch_impl = fetch_impl

    def embed_texts(self, texts: List[str], options: Optional[Dict[str, Any]] = None) -> List[List[float]]:
        options = options or {}
        headers = {"content-type": "application/json"}
        if self.api_key:
            headers["authorization"] = f"Bearer {self.api_key}"
        payload = {
            "model": self.model,
            "input": texts,
            "normalize": self.normalize,
            "dimensions": self.dimensions,
            "inputType": options.get("inputType", "passage"),
        }
        if self.fetch_impl is not None:
            response = self.fetch_impl(self.endpoint, json=payload, headers=headers)
        else:
            response = httpx.post(self.endpoint, json=payload, headers=headers, timeout=60)

        if not response_is_success(response):
            raise EmbeddingProviderError(
                f"Embedding provider failed with HTTP {get_response_status(response)}"
            )

        embeddings = extract_embeddings(response_json(response))
        validate_embeddings(
            embeddings, expected_count=len(texts), dimensions=self.dimensions
        )
        return embeddings


class EmbeddingGenerator:
    def __init__(
        self,
        config: EmbeddingConfig,
        provider: Any,
        cache: Optional[Dict[str, List[float]]] = None,
    ):
        self.config = config
        self.provider = provider
        self.cache = cache if cache is not None else {}

    def embed_chunks(self, chunks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        uncached = []
        embedded_chunks = []

        for chunk in chunks:
            cache_key = build_cache_key(chunk, self.config)
            if cache_key in self.cache:
                embedded_chunks.append(
                    attach_embedding(chunk, self.cache[cache_key], self.config)
                )
            else:
                uncached.append({"chunk": chunk, "cacheKey": cache_key})

        if uncached:
            embeddings = self.provider.embed_texts(
                [
                    item["chunk"].get("embeddingText") or item["chunk"].get("text", "")
                    for item in uncached
                ],
                {"inputType": "passage"},
            )
            for index, item in enumerate(uncached):
                embedding = embeddings[index]
                self.cache[item["cacheKey"]] = embedding
                embedded_chunks.append(attach_embedding(item["chunk"], embedding, self.config))

        by_chunk_id = {chunk["chunkId"]: chunk for chunk in embedded_chunks}
        return [by_chunk_id[chunk["chunkId"]] for chunk in chunks]

    def embed_query(self, query: str) -> Dict[str, Any]:
        query_text = apply_query_instruction(query, self.config.query_instruction)
        embeddings = self.provider.embed_texts([query_text], {"inputType": "query"})
        validate_embeddings(embeddings, expected_count=1, dimensions=self.config.dimensions)
        return {
            "text": query_text,
            "embedding": embeddings[0],
            "embeddingModel": self.config.model,
            "embeddingDimensions": self.config.dimensions,
            "normalized": self.config.normalize,
        }


def create_embedding_generator(
    *,
    config: Optional[EmbeddingConfig] = None,
    provider: Optional[Any] = None,
    cache: Optional[Dict[str, List[float]]] = None,
    fetch_impl: Optional[Any] = None,
    env: Optional[Mapping[str, str]] = None,
) -> EmbeddingGenerator:
    active_config = config or create_embedding_config(env)
    active_provider = provider
    if active_provider is None:
        if active_config.endpoint:
            active_provider = HttpEmbeddingProvider(
                endpoint=active_config.endpoint,
                api_key=active_config.api_key,
                model=active_config.model,
                dimensions=active_config.dimensions,
                normalize=active_config.normalize,
                fetch_impl=fetch_impl,
            )
        else:
            active_provider = SentenceTransformerEmbeddingProvider(active_config)
    return EmbeddingGenerator(active_config, active_provider, cache)


def apply_query_instruction(query: str, instruction: str) -> str:
    normalized_query = str(query or "").strip()
    normalized_instruction = str(instruction or "").strip()
    if not normalized_instruction:
        return normalized_query
    return f"{normalized_instruction} {normalized_query}".strip()


def attach_embedding(chunk: Dict[str, Any], embedding: List[float], config: EmbeddingConfig) -> Dict[str, Any]:
    return {
        **chunk,
        "embedding": embedding,
        "embeddingMetadata": {
            "embeddingModel": config.model,
            "embeddingDimensions": config.dimensions,
            "normalized": config.normalize,
            "textHash": chunk.get("textHash"),
            "embeddedAt": datetime.now(timezone.utc).isoformat(),
        },
    }


def build_cache_key(chunk: Dict[str, Any], config: EmbeddingConfig) -> str:
    normalized = "normalized" if config.normalize else "raw"
    return f"{config.model}:{config.dimensions}:{normalized}:{chunk.get('textHash')}"


def extract_embeddings(payload: Any) -> List[List[float]]:
    if isinstance(payload, list) and payload and isinstance(payload[0], list):
        return payload
    if isinstance(payload, dict) and isinstance(payload.get("embeddings"), list):
        return payload["embeddings"]
    if isinstance(payload, dict) and isinstance(payload.get("data"), list):
        return [item["embedding"] for item in payload["data"]]
    raise EmbeddingProviderError("Embedding provider response did not include embeddings")


def validate_embeddings(
    embeddings: Any, *, expected_count: int, dimensions: Optional[int]
) -> None:
    if not isinstance(embeddings, list) or len(embeddings) != expected_count:
        raise EmbeddingProviderError("Embedding provider returned wrong count")
    for embedding in embeddings:
        if not isinstance(embedding, list):
            raise EmbeddingProviderError("Embedding must be an array")
        if dimensions and len(embedding) != dimensions:
            raise EmbeddingProviderError(
                f"Embedding dimension {len(embedding)} did not match expected {dimensions}"
            )
        if any(not isinstance(value, (int, float)) for value in embedding):
            raise EmbeddingProviderError("Embedding values must be numbers")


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

