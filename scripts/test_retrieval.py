#!/usr/bin/env python3
from __future__ import annotations

import argparse

from backend.ingestion.embeddings import create_embedding_generator
from backend.storage.chroma_vector_store import create_chroma_vector_store


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a simple Chroma retrieval smoke test.")
    parser.add_argument("query", nargs="?", default="What is the NAV?")
    parser.add_argument("--fund-id", default="dsp-multicap-fund")
    parser.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args()

    print(f'Querying: "{args.query}"')
    print("Loading embedding model...")
    embedding_generator = create_embedding_generator()
    vector_store = create_chroma_vector_store()

    print("Generating query embedding...")
    query_result = embedding_generator.embed_query(args.query)

    print("Searching Chroma...")
    results = vector_store.query(
        query_embedding=query_result["embedding"],
        fund_id=args.fund_id,
        top_k=args.top_k,
    )

    for result in results:
        print(f"{result['score']:.3f} {result['chunkId']}: {result['text']}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

