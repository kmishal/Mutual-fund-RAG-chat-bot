# Mutual Funds RAG Chatbot Architecture

## Purpose

This architecture describes an API-first Python backend for a safe,
source-grounded mutual fund RAG chatbot. The system answers factual questions
about a fixed set of tracked funds using trusted public source pages, primarily
Groww mutual fund pages.

The architecture is intentionally scoped to informational retrieval. It must not
become an investment advisor, portfolio optimizer, trading system, or
personalized recommendation engine.

## Architecture Goals

- Answer factual mutual fund questions from trusted retrieved content.
- Restrict retrieval to the fixed fund-source mapping.
- Provide concise, source-grounded responses.
- Refuse investment advice, predictions, rankings, and personalized strategy.
- Avoid collecting sensitive financial information.
- Make source data refreshable as public pages change.
- Keep each response auditable through source references.
- Keep the UI framework flexible until a later decision.

## Confirmed Technology Choices

- Backend framework: Python FastAPI.
- Backend language: Python.
- Product surface for now: API-first, with OpenAPI docs and tests.
- UI framework: deferred.
- LLM provider: Groq.
- Embedding model family: BGE, default `BAAI/bge-base-en-v1.5`.
- Embedding runtime: Python `sentence-transformers` or compatible BGE runtime.
- Vector database: Chroma DB v2 REST API.
- Metadata storage: read-only SQLite file generated from `config/funds.seed.json`.
- Source data: fixed Groww mutual fund URLs from the source registry.

## High-Level System Overview

```mermaid
flowchart TD
    Client[API Client or Future UI] --> API[FastAPI Backend]
    API --> SafetyIn[Input Safety Classifier]
    SafetyIn -->|Unsafe or disallowed| Refusal[Safe Refusal Response]
    SafetyIn -->|Allowed factual query| FundResolver[Fund Resolver]
    FundResolver --> Retriever[Retriever]
    Retriever --> VectorStore[(Chroma Vector Store)]
    Retriever --> MetadataStore[(SQLite Metadata Store)]
    VectorStore --> ContextBuilder[Context Builder]
    MetadataStore --> ContextBuilder
    ContextBuilder --> LLM[Groq Answer Generator]
    LLM --> SafetyOut[Output Safety Validator]
    SafetyOut --> API
    API --> Client

    SourceRegistry[Fixed Source Registry] --> Ingestion[Python Ingestion CLI]
    Ingestion --> Fetcher[Approved Source Fetcher]
    Fetcher --> Parser[Groww Parser]
    Parser --> Chunker[Chunker]
    Chunker --> Embeddings[BGE Embedding Generator]
    Embeddings --> VectorStore
    SourceRegistry --> MetadataBuilder[SQLite Metadata Builder]
    MetadataBuilder --> MetadataStore
```

## Core Components

### API Backend

FastAPI is the backend entrypoint. It exposes stable JSON contracts that any
future UI can consume.

Initial endpoints:

```text
GET /health
GET /funds
```

Future chat endpoint:

```text
POST /chat
```

Example chat request:

```json
{
  "message": "What is the exit load for DSP Multicap Fund?",
  "selectedFundId": "dsp-multicap-fund"
}
```

Example answer response:

```json
{
  "type": "answer",
  "answer": "DSP Multicap Fund has an exit load as stated in the retrieved source content.",
  "sources": [
    {
      "fundId": "dsp-multicap-fund",
      "fundName": "DSP Multicap Fund",
      "url": "https://groww.in/mutual-funds/dsp-multicap-fund-direct-growth",
      "fetchedAt": "2026-07-02T00:00:00+05:30"
    }
  ],
  "confidence": "source-grounded"
}
```

Example refusal response:

```json
{
  "type": "refusal",
  "answer": "I can only provide factual mutual fund information from trusted public sources for the tracked funds. I cannot recommend buying, selling, holding, ranking funds, or predicting future returns.",
  "sources": []
}
```

### Source Registry

The source registry is the fixed mapping of tracked funds to trusted Groww URLs.
The backend must not retrieve arbitrary mutual fund pages outside this mapping.

Canonical source:

```text
config/funds.seed.json
```

Required fields:

```json
{
  "id": "dsp-multicap-fund",
  "name": "DSP Multicap Fund",
  "aliases": ["DSP Multicap", "DSP Multicap Direct Growth"],
  "sourceType": "groww",
  "sourceUrl": "https://groww.in/mutual-funds/dsp-multicap-fund-direct-growth",
  "status": "active"
}
```

### SQLite Metadata Store

SQLite remains the source of truth for stable fund metadata at runtime.

Responsibilities:

- Store fund IDs, names, aliases, source URLs, source type, and status.
- Open in read-only mode for API/runtime use.
- Be generated from the seed registry through a Python CLI.
- Never be written by normal chat requests.

### Ingestion Pipeline

The ingestion pipeline fetches trusted source pages, parses fund facts, chunks
source text, generates embeddings, and writes Chroma records.

Flow:

```text
1. Load active funds from read-only SQLite
2. Fetch each approved Groww source URL
3. Parse HTML into structured fields and text sections
4. Save parsed output under data/parsed/
5. Chunk parsed documents into field and section chunks
6. Generate BGE embeddings
7. Delete old chunks for the fund
8. Upsert new chunks into Chroma
```

Failure behavior:

- If fetch fails, keep previous parsed/vector data when available.
- If no prior data exists, mark the fund unavailable.
- Do not invent missing fund data.

### Groww Parser

The parser converts fetched source pages into a normalized parsed document.

Target fields:

- `category`
- `riskLevel`
- `nav`
- `expenseRatio`
- `exitLoad`
- `fundManager`
- `benchmark`
- `taxCategory`
- `lockInRules`
- `topHoldings`
- `schemeDetails`

Missing values must be stored as `null`.

### Chunking

The chunker uses a field-first strategy:

- Create concise field chunks for each non-empty parsed field.
- Split holdings into manageable holdings chunks.
- Clean overview text before creating secondary section chunks.
- Exclude navigation, footer, CTA, and repeated low-value page text.
- Attach stable fund/source/chunk metadata and a text hash.

Required chunk metadata:

- `chunkId`
- `fundId`
- `fundName`
- `sourceUrl`
- `sourceType`
- `status`
- `fetchedAt`
- `parserVersion`
- `chunkType`
- `chunkSubtype`
- `fieldName`
- `sectionName`
- `sequenceNumber`
- `textHash`
- `embeddingModel`
- `embeddingDimensions`
- `normalized`
- `embeddedAt`

### Embeddings

Default model:

```text
BAAI/bge-base-en-v1.5
```

Rules:

- Generate passage embeddings for indexed chunks.
- Apply the BGE query instruction only to user queries.
- Store embedding metadata with every Chroma record.
- Rebuild or version Chroma when the embedding runtime, model, dimensions, or
  normalization policy changes.
- Support an optional HTTP embedding endpoint for production alternatives.

### Chroma Vector Store

The Chroma adapter uses the v2 REST API.

Responsibilities:

- Ensure the target collection exists.
- Delete chunks by `fundId` before replacing a fund.
- Upsert chunks with documents, embeddings, and metadata.
- Query with `fundId` filters.
- Normalize Chroma query responses into evidence records.

Default collection:

```text
mutual_fund_chunks
```

Default v2 tenant and database:

```text
default_tenant
default_database
```

### Retrieval and Chat Orchestration

Retrieval and chat are future backend phases after the ingestion foundation.

Required behavior:

- Classify unsafe input before retrieval.
- Resolve a tracked fund from `selectedFundId`, exact names, aliases, and
  conservative partial matches.
- Return clarification for ambiguous tracked fund references.
- Return unsupported/unavailable responses for unsupported funds.
- Retrieve only from the resolved `fundId`.
- Return unavailable when evidence is missing or insufficient.
- Generate answers only from retrieved evidence.
- Validate output safety and grounding before returning.

### UI Boundary

The initial UI is a simple static chat client hosted by the Python FastAPI
backend.

Current implications:

- FastAPI serves the UI at `/`.
- The UI consumes `GET /funds` and `POST /chat`.
- Existing Next.js files remain legacy scaffolding and are not part of the
  target backend architecture.
- A future UI may still be rebuilt in Next.js, a mobile client, or any other
  client that consumes the JSON API and preserves the safety constraints.

## Environment Variables

```text
GROQ_API_KEY
GROQ_CHAT_MODEL
GROQ_MAX_TOKENS
GROQ_CONTEXT_MAX_ITEMS
GROQ_EVIDENCE_CHAR_LIMIT
BGE_EMBEDDING_MODEL
BGE_EMBEDDING_DIMENSIONS
BGE_NORMALIZE_EMBEDDINGS
BGE_QUERY_INSTRUCTION
BGE_EMBEDDING_ENDPOINT
BGE_EMBEDDING_API_KEY
CHROMA_URL
CHROMA_COLLECTION_NAME
CHROMA_TENANT
CHROMA_DATABASE
CHROMA_PERSIST_PATH
SQLITE_METADATA_PATH
INGESTION_SCHEDULE
```

## Deployment and Operations

- Run FastAPI on the selected Python-capable host.
- Bundle `data/metadata.sqlite` with the deployed backend.
- Keep Chroma reachable through `CHROMA_URL`.
- Run ingestion through GitHub Actions on a schedule and manually.
- Do not update Chroma during normal chat requests.
- Do not log credentials, account identifiers, PAN/tax identifiers, bank
  details, or transaction details.

## Non-Goals

- No personalized investment advice.
- No buy/sell/hold/ranking recommendations.
- No return predictions.
- No account access or transaction handling.
- No arbitrary web retrieval for unsupported funds.
- No UI framework commitment in the backend rewrite.
