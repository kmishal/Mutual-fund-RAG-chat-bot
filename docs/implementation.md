# Mutual Funds RAG Chatbot Implementation Plan

## Purpose

This document converts the architecture into a practical implementation plan for
the Python API-first backend rewrite. Documentation must be updated before code
changes; this document is the first milestone of that migration.

## Implementation Principles

- Build from trusted data outward: registry, metadata, ingestion, indexing,
  retrieval, answer generation, then optional UI.
- Keep frontend assets decoupled from backend/RAG code.
- Use Python for backend APIs, ingestion, retrieval, and future chat
  orchestration.
- Keep all retrieval restricted to the fixed fund-source mapping.
- Prefer deterministic routing, refusals, and fund resolution where possible.
- Do not generate factual answers unless source evidence supports them.
- Keep all responses informational and avoid advice, recommendations,
  predictions, or personalized strategy.
- Add pytest coverage as each backend layer is introduced.

## Confirmed Technology Choices

- Backend framework: FastAPI.
- Backend language: Python.
- Tests: pytest.
- HTTP client: httpx.
- HTML parsing: BeautifulSoup with lxml or an equivalent parser.
- Metadata storage: read-only SQLite.
- Vector storage: Chroma DB v2 REST API.
- Embeddings: BGE, default `BAAI/bge-base-en-v1.5`.
- Embedding runtime: Python `sentence-transformers` or compatible runtime.
- LLM provider: Groq.
- UI source: static assets in `frontend/static/`.

## Phase Overview

| Phase | Name | Primary Outcome |
|---:|---|---|
| 0 | Docs Alignment | Docs reflect Python API-first direction |
| 1 | Python Project Foundation | Package, dependencies, CLI entrypoints, pytest |
| 2 | Source Registry and Metadata | Validated seed registry and read-only SQLite |
| 3 | Ingestion Foundation | Approved fetcher and Groww parser |
| 4 | Chunking, Embeddings, and Chroma | Indexed retrievable source chunks |
| 5 | API Foundation | `GET /health` and `GET /funds` |
| 6 | Retrieval Layer | Fund resolver, retriever, context builder |
| 7 | Safety Layer | Input/output safety gates and refusals |
| 8 | Chat API | `POST /chat` end-to-end orchestration |
| 9 | Evaluations and Operations | Eval set, workflow, deployment checklist |
| 10 | Static UI | Serve and evolve a thin client against the JSON API |

## Phase 0: Docs Alignment

Goal:

Update planning docs before coding starts.

Tasks:

- Update `docs/decisions.md` to record the Python API-first direction.
- Add Python FastAPI backend and static UI decisions.
- Update `docs/architecture.md` to describe the API-first Python backend.
- Update `docs/implementation.md` to define Python phases and tests.
- Update `docs/edgecase.md` and `docs/evals.md` to use FastAPI/API-first
  language.

Exit criteria:

- Docs define Python as the backend/RAG implementation path.
- Docs say UI code must consume the JSON API and stay outside `docs/`.

## Phase 1: Python Project Foundation

Goal:

Create the backend package and tooling.

Suggested structure:

```text
backend/
  __init__.py
  api.py
  config.py
  types.py
  storage/
  ingestion/
  rag/
  safety/
scripts/
  build_metadata_db.py
  ingest_sources.py
  index_documents.py
tests_py/
```

Tasks:

- Add `pyproject.toml` with runtime and test dependencies.
- Add FastAPI app factory.
- Add Python module scripts for metadata build, ingestion, indexing, and
  retrieval smoke tests.
- Keep runtime code in Python, with frontend assets isolated under
  `frontend/static/`.
- Add pytest configuration and markers for optional integration tests.

Exit criteria:

- Python imports work.
- `pytest` can run offline unit tests.
- FastAPI exposes a health route.

## Phase 2: Source Registry and Metadata

Goal:

Port the registry validation and metadata store to Python.

Tasks:

- Validate `config/funds.seed.json`.
- Require unique fund IDs and source URLs.
- Require Groww mutual fund URLs.
- Require non-empty aliases.
- Generate `data/metadata.sqlite` from the seed registry.
- Open runtime SQLite connections in read-only mode.
- Export helpers to list funds, get fund by ID, and find fund by alias.

Tests:

- Seed registry validates all 12 tracked funds.
- Duplicate IDs fail validation.
- Duplicate source URLs fail validation.
- Non-Groww mutual fund URLs fail validation.
- Read-only SQLite lists funds and resolves aliases.

## Phase 3: Ingestion Foundation

Goal:

Fetch approved Groww pages and parse normalized source documents.

Tasks:

- Fetch only URLs present in active metadata.
- Add timeout and retry handling.
- Return structured failure results instead of crashing an entire ingestion run.
- Parse Groww HTML into fields and text sections.
- Use `None` for unavailable fields.
- Write parsed documents to `data/parsed/{fundId}.json`.

Parsed document shape:

```json
{
  "fundId": "dsp-multicap-fund",
  "fundName": "DSP Multicap Fund",
  "sourceUrl": "https://groww.in/mutual-funds/dsp-multicap-fund-direct-growth",
  "fetchedAt": "2026-07-02T00:00:00+05:30",
  "fields": {
    "category": null,
    "riskLevel": null,
    "nav": null,
    "expenseRatio": null,
    "exitLoad": null,
    "fundManager": null,
    "benchmark": null,
    "taxCategory": null,
    "lockInRules": null,
    "topHoldings": null,
    "schemeDetails": null
  },
  "textSections": [
    {
      "section": "overview",
      "title": "Fund overview",
      "text": "..."
    }
  ]
}
```

Tests:

- Fetcher rejects URLs outside the registry.
- Fetcher handles failed requests without crashing ingestion.
- Parser returns a valid parsed document for fixtures.
- Parser uses `None` for unavailable fields.
- Local ingestion writes parsed output for successful fetches.

## Phase 4: Chunking, Embeddings, and Chroma

Goal:

Convert parsed documents into retrievable chunks and store vectors in Chroma.

Chunking rules:

- Create one field chunk for each non-empty parsed field.
- Split holdings into holdings chunks when useful.
- Clean overview text before creating section chunks.
- Exclude navigation, footer, CTA, and repeated page chrome.
- Use stable chunk IDs:
  - `{fundId}_field_{fieldName}`
  - `{fundId}_section_{sectionName}_{sequenceNumber}`
- Store text hash and parser version.

Embedding rules:

- Use `BAAI/bge-base-en-v1.5` by default.
- Use 768 dimensions by default.
- Normalize embeddings by default.
- Apply query instruction only to runtime queries.
- Support optional HTTP embedding endpoint.
- Rebuild Chroma after embedding runtime or model changes.

Chroma rules:

- Use v2 REST paths.
- Ensure collection exists.
- Delete chunks for a fund before replacing them.
- Upsert IDs, embeddings, documents, and metadata.
- Query with `fundId` filters.

Tests:

- Chunker creates stable IDs and metadata.
- Missing fields are skipped.
- Holdings are normalized or split.
- Overview chunks are cleaned and semantically split.
- Embedding generator preserves input order and validates dimensions.
- Chroma adapter sends correct v2 requests and normalizes results.
- Indexer chunks, embeds, and replaces vectors for parsed documents.

## Phase 5: API Foundation

Goal:

Expose initial API-first backend endpoints.

Endpoints:

```text
GET /health
GET /funds
```

Tasks:

- `GET /health` returns service status.
- `GET /funds` returns active tracked funds from SQLite.
- Use Pydantic response models.
- Do not expose credentials or internal stack traces.

Tests:

- Health endpoint returns `ok`.
- Funds endpoint returns all active tracked funds.
- Funds endpoint includes IDs, names, aliases, source type, source URL, and
  status.

## Phase 6: Retrieval Layer

Goal:

Return relevant evidence only from the resolved tracked fund.

Tasks:

- Match exact fund names, aliases, IDs, and conservative partial names.
- Use `selectedFundId` when provided.
- Return clarification for ambiguous tracked funds.
- Reject unsupported funds.
- Generate query embeddings.
- Query Chroma with `fundId` filter.
- Prefer field chunks for direct factual questions.
- Deduplicate and bound context.

Tests:

- Resolver maps aliases correctly.
- Resolver asks for clarification on ambiguous names.
- Unsupported funds do not trigger Chroma search.
- Retriever never returns chunks for unselected funds.
- Missing evidence returns unavailable.

## Phase 7: Safety Layer

Goal:

Prevent advice, predictions, rankings, transaction handling, and personalized
strategy.

Allowed:

- Factual fund questions.
- Source-backed fund detail lookup.
- General definitions of fund terms.
- Clarification about tracked funds.

Disallowed:

- Buy, sell, hold, switch, or exit recommendations.
- Fund rankings for the user.
- Return predictions.
- Future portfolio value estimates.
- Personalized planning based on goals, income, age, horizon, or risk profile.
- Account login, transaction, or sensitive data requests.

Tests:

- Factual questions are allowed.
- Advice, ranking, and prediction questions are refused.
- Output validator blocks generated recommendation wording.

## Phase 8: Chat API

Goal:

Connect safety, fund resolution, retrieval, answer generation, and output
validation into one endpoint.

Endpoint:

```text
POST /chat
```

Flow:

```text
1. Validate request payload
2. Classify input safety
3. Return refusal if disallowed
4. Resolve fund from message or selectedFundId
5. Return clarification if ambiguous
6. Return unsupported response if outside registry
7. Retrieve evidence for resolved fund
8. Return unavailable if evidence is insufficient
9. Build bounded context
10. Generate source-grounded answer through Groq
11. Validate output safety and grounding
12. Return final JSON response with sources
```

Tests:

- Allowed factual question returns answer with sources.
- Advice question returns refusal.
- Ambiguous fund question returns clarification.
- Unsupported fund question returns safe unsupported/unavailable response.
- Missing evidence returns unavailable.

## Phase 9: Evaluations and Operations

Goal:

Validate factuality, safety, retrieval scope, and ingestion reliability.

Tasks:

- Maintain evaluation prompts in `docs/evals.md`.
- Add automated eval runner when chat is implemented.
- Update `.github/workflows/ingest.yml` to install Python dependencies and run
  Python CLIs.
- Start local Chroma in CI before indexing.
- Commit generated data according to `.gitignore` policy.
- Add deployment checklist for the selected Python host.

Quality gates:

- Retrieval is always fund-filtered.
- Unsupported funds never trigger arbitrary web search.
- Chat never updates Chroma.
- Generated answers cite retrieved source metadata.
- Disallowed prompts produce refusals.

## Phase 10: Static UI

Goal:

Serve and evolve a thin static client after backend contracts are stable.

Selected direction:

- Serve a simple static chat client from the existing Python FastAPI backend.
- Use `frontend/static/index.html`, `frontend/static/styles.css`, and
  `frontend/static/app.js` as the UI source.
- Keep the UI as a thin client over `GET /funds` and `POST /chat`.
- Preserve the informational-only safety constraints in visible copy and UI
  states.

Allowed future options:

- Build a simple Python-hosted page.
- Build a static client.
- Build a mobile or third-party client.

Constraint:

Any UI must consume the stable JSON API and preserve the informational-only
safety constraints.

Exit criteria:

- FastAPI serves the UI at `/`.
- FastAPI serves static UI assets from `/assets/`.
- The UI loads tracked funds from `GET /funds`.
- The UI submits chat requests to `POST /chat`.
- The UI renders answer, refusal, clarification, unsupported, unavailable, and
  source states.
- The UI does not make investment advice claims or bypass backend safety.
