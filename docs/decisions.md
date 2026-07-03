# Mutual Funds RAG Chatbot Decisions

## Purpose

This document records the technical and product decisions that guide implementation.
The current direction is a Python, API-first backend with the UI framework deferred.

Use this document with:

- `docs/context.md`
- `docs/architecture.md`
- `docs/implementation.md`
- `docs/edgecase.md`
- `docs/evals.md`

## Decision Summary

| ID | Decision | Status |
|---|---|---|
| D-001 | Build an informational-only mutual fund RAG chatbot | Accepted |
| D-002 | Restrict scope to a fixed tracked-fund registry | Accepted |
| D-003 | Use Groww pages as trusted source URLs | Accepted |
| D-004 | Use Next.js with JavaScript for the full app | Superseded |
| D-005 | Use Groq for LLM answer generation | Accepted |
| D-006 | Use BGE embeddings | Accepted |
| D-007 | Use Chroma DB for vector storage and retrieval | Accepted |
| D-008 | Use read-only SQLite for stable metadata | Accepted |
| D-009 | Update Chroma only through ingestion | Accepted |
| D-010 | Refuse advice, predictions, rankings, and account actions | Accepted |
| D-011 | Require source-grounded answers | Accepted |
| D-012 | Deploy on Railway or an equivalent Python-capable host | Accepted |
| D-013 | Run BGE embeddings in Python | Accepted |
| D-014 | Use GitHub Actions for scheduled and manual ingestion | Accepted |
| D-015 | Use Chroma DB v2 API | Accepted |
| D-016 | Use Python FastAPI for the backend | Accepted |
| D-017 | Serve an initial simple UI from FastAPI | Accepted |

## D-001: Informational-Only RAG Chatbot

Decision:

Build a chatbot that answers factual mutual fund questions using retrieved source
content only.

Implications:

- The chatbot can explain factual details such as risk level, expense ratio,
  exit load, fund manager, holdings, benchmark, tax category, and lock-in rules.
- The chatbot must not recommend buying, selling, holding, switching, exiting,
  ranking funds, or predicting fund performance.

## D-002: Fixed Tracked-Fund Registry

Decision:

Answer only for the fixed list of tracked mutual funds.

Implications:

- Unsupported funds must not trigger arbitrary web search.
- Retrieval must be filtered by resolved tracked `fundId`.
- Ambiguous tracked fund references should return clarification instead of
  guessing.

## D-003: Groww Source URLs

Decision:

Use the mapped Groww mutual fund pages as trusted source URLs.

Implications:

- Ingestion fetches only approved Groww URLs from the source registry.
- Non-Groww URLs fail validation unless a future decision explicitly adds more
  trusted sources.
- If Groww content is unavailable or incomplete, the chatbot returns
  `unavailable` instead of guessing.

## D-004: Next.js With JavaScript

Decision:

This decision is superseded. Next.js is no longer the required app, API, or UI
framework.

Implications:

- Existing Next.js files may remain as disposable legacy scaffolding during the
  migration.
- New backend and RAG work should be implemented in Python.
- The UI framework remains deferred by D-017.

## D-005: Groq for LLM Answer Generation

Decision:

Use Groq as the LLM provider for answer generation.

Implications:

- Environment configuration includes `GROQ_API_KEY` and `GROQ_CHAT_MODEL`.
- The default model is `llama-3.1-8b-instant`.
- Prompt size is intentionally bounded with conservative answer and evidence
  limits to fit the model's rate limits.
- The answer generator receives bounded retrieved context.
- Groq output must pass output safety and grounding validation.

## D-006: BGE Embeddings

Decision:

Use `BAAI/bge-base-en-v1.5` as the default BGE embedding model.

Implications:

- The default vector size is 768 dimensions.
- The same embedding model, normalization policy, and query instruction must be
  used for indexing and retrieval.
- Chroma collections must be rebuilt or versioned when the embedding model,
  runtime, or dimensions change.

## D-007: Chroma DB for Vector Storage

Decision:

Use Chroma DB to store vector-search documents, embeddings, and chunk-level
retrieval metadata.

Implications:

- Environment configuration includes `CHROMA_URL`, `CHROMA_COLLECTION_NAME`,
  `CHROMA_TENANT`, and `CHROMA_DATABASE` when needed.
- Every chunk includes fund, source, chunk, parser, and embedding metadata.
- Retrieval always filters by resolved tracked `fundId`.
- Chroma is not the source of truth for stable fund registry data.

## D-008: Read-Only SQLite Metadata Registry

Decision:

Use a read-only SQLite file committed in the repo as the stable metadata
registry.

Implications:

- Runtime code opens SQLite in read-only mode.
- Metadata updates are generated from `config/funds.seed.json` and committed.
- SQLite stores fund records, aliases, source URLs, source type, and status.

## D-009: Chroma Updates Only Through Ingestion

Decision:

Chroma DB is updated through ingestion jobs, not normal chat requests.

Implications:

- Chat endpoints read from SQLite and Chroma.
- Chat endpoints do not scrape Groww or update Chroma inline.
- Manual or scheduled ingestion fetches Groww pages, chunks content, generates
  BGE embeddings, and upserts Chroma.
- If Chroma lacks evidence, chat returns `unavailable`.

## D-010: Safety Refusals

Decision:

Refuse investment advice, predictions, rankings, transaction/account access, and
personalized strategy.

Implications:

- Unsafe prompts are refused before retrieval when possible.
- Refusals are short and may redirect users to factual questions.
- Output validation blocks recommendation or prediction language.

## D-011: Source-Grounded Answers

Decision:

Every factual answer must be grounded in retrieved source evidence and include
source metadata.

Implications:

- If evidence is missing, return `unavailable`.
- Do not answer from model memory.
- Include source references in API responses.

## D-012: Deployment Target

Decision:

Deploy on Railway or an equivalent Python-capable host.

Implications:

- The deployed backend runs FastAPI.
- The read-only SQLite file is bundled with the app.
- Chroma must be reachable through `CHROMA_URL`.
- Production settings must include Groq, BGE, Chroma, SQLite, and ingestion
  configuration.

## D-013: Python BGE Embedding Runtime

Decision:

Run BGE embeddings in Python, using `sentence-transformers` by default or an
equivalent compatible BGE runtime.

Implications:

- The previous Node `@huggingface/transformers` ONNX runtime is retired for new
  backend work.
- `BGE_EMBEDDING_ENDPOINT` remains optional for an external embedding service.
- After migration, rebuild Chroma to avoid mixing vectors generated by different
  runtimes.

## D-014: GitHub Actions for Scheduled Ingestion

Decision:

Use GitHub Actions for scheduled and manual ingestion.

Implications:

- The workflow uses Python dependency installation and Python ingestion CLIs.
- Manual dispatch supports an optional `fund_id` input.
- The workflow starts Chroma, runs fetch/parse and indexing, then commits
  updated generated data according to repository ignore policy.

## D-015: Chroma DB v2 API

Decision:

Use the Chroma DB v2 REST API for all vector store operations.

Implications:

- API paths use `/api/v2/tenants/{tenant}/databases/{database}/collections/...`.
- Defaults are `default_tenant` and `default_database`.
- The adapter supports collection creation, fund-scoped delete, upsert, and
  query.

## D-016: Python FastAPI Backend

Decision:

Use Python with FastAPI for backend APIs, ingestion, retrieval orchestration,
and future chat orchestration.

Implications:

- API-first endpoints are the product surface until UI is selected.
- Core modules live in a Python backend package.
- Tests use `pytest`.
- CLI scripts run through Python modules rather than Node scripts.

## D-017: Initial Python-Hosted UI

Decision:

Serve an initial simple static chat UI from the Python FastAPI backend.

Implications:

- FastAPI serves `docs/stitch_fund_facts_assistant/code.html` at `/`.
- Any UI client must consume the stable JSON API contracts.
- The initial UI calls `GET /funds` and `POST /chat`.
- Existing Next.js files remain legacy scaffolding unless a future decision
  keeps or rebuilds them.
- The UI must preserve informational-only copy and must not bypass backend
  safety.

## Deferred Decisions

- Exact Groq chat model name
- Chroma hosting mode for production
- Whether to keep the simple Python-hosted UI, replace it with Next.js, or build
  another client for the long-term product surface
- Whether to keep, remove, or replace the legacy Next.js shell
