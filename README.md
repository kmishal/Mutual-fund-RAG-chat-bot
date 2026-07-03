# Mutual Funds RAG Chatbot

An API-first Python backend for a safe, source-grounded RAG chatbot that answers
factual questions about a fixed set of tracked mutual funds.

## Current Direction

- Python FastAPI backend
- UI framework deferred
- Groq as the LLM provider
- BGE embeddings through Python
- Chroma DB for vector retrieval
- Read-only SQLite metadata registry
- Fixed Groww source allowlist for all tracked funds
- Documentation-first implementation plan

The existing Next.js shell is legacy scaffolding and is not the required UI.

## Local Setup

```bash
python3 -m pip install ".[test]"
```

Run the API:

```bash
uvicorn backend.api.app:app --reload
```

The API will run at:

```text
http://localhost:8000
```

The Python-hosted UI is served at:

```text
http://localhost:8000/
```

Useful endpoints:

```text
GET /
GET /health
GET /funds
POST /chat
```

## Scripts

```bash
python3 scripts/build_metadata_db.py
python3 scripts/ingest_sources.py
python3 scripts/index_documents.py
python3 scripts/test_retrieval.py "What is the NAV?"
python3 scripts/eval_chat.py --suite safety
python3 -m pytest
```

The package also keeps npm aliases for convenience:

```bash
npm run api:dev
npm run chroma:run
npm run metadata:build
npm run ingest:sources
npm run index:documents
npm run eval:chat
npm test
```

## Environment

Create a local `.env` from `.env.example` and fill in provider values as needed.

Required or supported environment keys:

- `GROQ_API_KEY`
- `GROQ_CHAT_MODEL`
- `GROQ_MAX_TOKENS`
- `GROQ_CONTEXT_MAX_ITEMS`
- `GROQ_EVIDENCE_CHAR_LIMIT`
- `BGE_EMBEDDING_MODEL`
- `BGE_EMBEDDING_DIMENSIONS`
- `BGE_NORMALIZE_EMBEDDINGS`
- `BGE_QUERY_INSTRUCTION`
- `BGE_EMBEDDING_ENDPOINT`
- `BGE_EMBEDDING_API_KEY`
- `CHROMA_URL`
- `CHROMA_COLLECTION_NAME`
- `CHROMA_TENANT`
- `CHROMA_DATABASE`
- `CHROMA_PERSIST_PATH`
- `SQLITE_METADATA_PATH`
- `INGESTION_SCHEDULE`

## Local Chroma

The repo reserves `data/chroma/` as the local Chroma persistence folder. Start
Chroma locally with:

```bash
chroma run --path ./data/chroma
```

Then keep the backend pointed at:

```env
CHROMA_URL=http://localhost:8000
CHROMA_COLLECTION_NAME=mutual_fund_chunks
CHROMA_TENANT=default_tenant
CHROMA_DATABASE=default_database
CHROMA_PERSIST_PATH=./data/chroma
```

After migrating from the old Node embedding runtime, rebuild Chroma with
Python-generated embeddings before relying on retrieval quality.

## Chat Evaluations

Run no-credential safety and routing checks with:

```bash
python3 scripts/eval_chat.py --suite safety
```

After Chroma is indexed and `GROQ_API_KEY` plus `GROQ_CHAT_MODEL` are set, run
the stricter live gate:

```bash
python3 scripts/eval_chat.py --suite all --strict-live
```

## Documentation

Project planning lives in `docs/`:

- `docs/context.md`
- `docs/architecture.md`
- `docs/implementation.md`
- `docs/edgecase.md`
- `docs/evals.md`
- `docs/deployment.md`
- `docs/decisions.md`
