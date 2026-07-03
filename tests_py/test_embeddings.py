from __future__ import annotations

import pytest

from backend.ingestion.embeddings import (
    EmbeddingConfig,
    EmbeddingProviderError,
    HttpEmbeddingProvider,
    apply_query_instruction,
    create_embedding_config,
    create_embedding_generator,
)
from tests_py.conftest import MockResponse


def create_chunk(chunk_id, text_hash, text):
    return {
        "chunkId": chunk_id,
        "text": text,
        "embeddingText": text,
        "textHash": text_hash,
        "chunkType": "field",
        "fieldName": "nav",
    }


def test_embedding_config_defaults_to_bge_base_english_v15():
    config = create_embedding_config({})

    assert config.model == "BAAI/bge-base-en-v1.5"
    assert config.dimensions == 768
    assert config.normalize is True
    assert "searching relevant passages" in config.query_instruction


def test_embedding_generator_batches_uncached_chunks_and_preserves_input_order():
    calls = []

    class Provider:
        def embed_texts(self, texts, options):
            calls.append({"texts": texts, "options": options})
            return [[index + 1, index + 2, index + 3] for index, _ in enumerate(texts)]

    generator = create_embedding_generator(
        config=EmbeddingConfig(dimensions=3),
        provider=Provider(),
    )
    chunks = [
        create_chunk("chunk-1", "hash-1", "first"),
        create_chunk("chunk-2", "hash-2", "second"),
    ]

    embedded_chunks = generator.embed_chunks(chunks)

    assert len(calls) == 1
    assert calls[0]["texts"] == ["first", "second"]
    assert calls[0]["options"]["inputType"] == "passage"
    assert [chunk["chunkId"] for chunk in embedded_chunks] == ["chunk-1", "chunk-2"]
    assert embedded_chunks[0]["embedding"] == [1, 2, 3]
    assert (
        embedded_chunks[0]["embeddingMetadata"]["embeddingModel"]
        == "BAAI/bge-base-en-v1.5"
    )


def test_embedding_generator_avoids_provider_calls_for_cached_chunk_text():
    call_count = 0

    class Provider:
        def embed_texts(self, texts, options):
            nonlocal call_count
            call_count += 1
            return [[1, 2, 3] for _ in texts]

    generator = create_embedding_generator(
        config=EmbeddingConfig(dimensions=3, query_instruction=""),
        provider=Provider(),
    )
    chunks = [create_chunk("chunk-1", "hash-1", "same")]

    generator.embed_chunks(chunks)
    generator.embed_chunks(chunks)

    assert call_count == 1


def test_query_embedding_applies_bge_query_instruction():
    observed = {}

    class Provider:
        def embed_texts(self, texts, options):
            observed["text"] = texts[0]
            observed["options"] = options
            return [[1, 2, 3]]

    generator = create_embedding_generator(
        config=EmbeddingConfig(dimensions=3),
        provider=Provider(),
    )

    result = generator.embed_query("What is the NAV?")

    assert (
        observed["text"]
        == "Represent this sentence for searching relevant passages: What is the NAV?"
    )
    assert observed["options"]["inputType"] == "query"
    assert result["embedding"] == [1, 2, 3]


def test_http_embedding_provider_validates_returned_dimensions():
    provider = HttpEmbeddingProvider(
        endpoint="https://embedding.example.test/embed",
        model="BAAI/bge-base-en-v1.5",
        dimensions=3,
        normalize=True,
        fetch_impl=lambda *_args, **_kwargs: MockResponse(
            status_code=200, payload={"embeddings": [[1, 2]]}
        ),
    )

    with pytest.raises(EmbeddingProviderError):
        provider.embed_texts(["short text"])


def test_query_instruction_helper_leaves_passages_untouched_elsewhere():
    assert (
        apply_query_instruction("What is the exit load?", "Represent:")
        == "Represent: What is the exit load?"
    )
    assert (
        apply_query_instruction("What is the exit load?", "")
        == "What is the exit load?"
    )

