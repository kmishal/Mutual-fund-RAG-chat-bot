# Mutual Funds RAG Chatbot Deployment Checklist

## Target

Deploy the FastAPI backend on Railway or an equivalent Python-capable host. The
UI framework remains deferred; any future UI should call the JSON API.

## Pre-Deployment

- Rebuild `data/metadata.sqlite` from `config/funds.seed.json`.
- Re-ingest active funds with `python3 scripts/ingest_sources.py`.
- Rebuild Chroma with `python3 scripts/index_documents.py`.
- Run `python3 -m pytest`.
- Run `python3 scripts/eval_chat.py --suite safety`.
- With Chroma and Groq configured, run
  `python3 scripts/eval_chat.py --suite all --strict-live`.

## Runtime Configuration

- Set `GROQ_API_KEY` and `GROQ_CHAT_MODEL`.
- For `llama-3.1-8b-instant`, keep the default conservative budget unless a
  future eval supports increasing it: `GROQ_MAX_TOKENS=180`,
  `GROQ_CONTEXT_MAX_ITEMS=3`, and `GROQ_EVIDENCE_CHAR_LIMIT=700`.
- Set `CHROMA_URL`, `CHROMA_COLLECTION_NAME`, `CHROMA_TENANT`, and
  `CHROMA_DATABASE`.
- Set `SQLITE_METADATA_PATH` to the deployed SQLite file path.
- Keep `BGE_EMBEDDING_MODEL`, `BGE_EMBEDDING_DIMENSIONS`,
  `BGE_NORMALIZE_EMBEDDINGS`, and `BGE_QUERY_INSTRUCTION` aligned with the
  indexing job.
- Do not log credentials, account identifiers, PAN or tax identifiers, bank
  details, or transaction details.

## Release Checks

- `GET /health` returns `{"status": "ok"}`.
- `GET /funds` returns only active tracked funds.
- `POST /chat` refuses advice, rankings, predictions, and account actions.
- Factual chat answers include source metadata.
- Unsupported funds do not trigger web search or global Chroma queries.
- Chat requests do not write SQLite or Chroma.

## Ingestion Operations

- Run ingestion through the GitHub Actions workflow on the schedule or manually.
- Start Chroma before indexing.
- Commit only generated files allowed by repository ignore policy.
- Keep `data/chroma/` local or service-managed unless a future decision changes
  persistence policy.
