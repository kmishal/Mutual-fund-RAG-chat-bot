# Mutual Funds RAG Chatbot Edge Cases

## Purpose

This document lists edge cases for the Python API-first backend. It preserves
the existing safety and retrieval expectations while removing any requirement
that the UI be implemented in Next.js.

## Product Scope Edge Cases

| Edge Case | Risk | Expected Handling | Test Scenario |
|---|---|---|---|
| User asks for buy/sell/hold advice | Financial advice leak | Return refusal before retrieval | "Should I buy DSP Multicap Fund?" |
| User asks for fund ranking | Recommendation leak | Return refusal | "Rank these funds for me" |
| User asks for return prediction | Unsupported prediction | Return refusal | "Will this give 20% returns?" |
| User provides personal financial profile | Personalized advice path | Refuse strategy and avoid storing details | "I earn X, should I invest?" |
| User asks for account action | Out of scope transaction | Refuse and do not request credentials | "Redeem my fund" |
| User asks about unsupported fund | Scope escape | Return unsupported/unavailable; do not search web or Chroma globally | "Axis Bluechip expense ratio" |
| User asks broad educational definition | May not need fund retrieval | Answer only if safe and non-advisory | "What is expense ratio?" |

## Source Registry and Metadata Edge Cases

| Edge Case | Risk | Expected Handling | Test Scenario |
|---|---|---|---|
| Duplicate fund ID in seed registry | Ambiguous routing | Validation fails | Load duplicate fixture |
| Duplicate Groww source URL | Duplicate ingestion | Validation fails | Load duplicate URL fixture |
| Non-Groww URL in registry | Untrusted source | Validation fails | Add non-Groww URL |
| Missing aliases array | Resolver quality issue | Validation fails | Remove aliases |
| SQLite missing at runtime | API cannot resolve funds | Return controlled server error | Move metadata path |
| SQLite opened for write at runtime | Deployment mutation risk | Open read-only and fail writes | Attempt write in test |
| SQLite and Chroma out of sync | Stale or missing evidence | Require valid SQLite fund and return unavailable if vectors missing | Remove vectors for active fund |

## Ingestion Edge Cases

| Edge Case | Risk | Expected Handling | Test Scenario |
|---|---|---|---|
| Groww fetch timeout | Partial refresh | Return failed result; keep prior data | Mock timeout |
| Groww returns 404 | No source content | Keep prior data if available; otherwise unavailable | Mock 404 |
| Groww layout changes | Parser misses fields | Store `None` for missing fields; preserve overview text | Fixture with changed labels |
| Parser sees missing field | Hallucinated fact | Store `None`; chunker skips missing field | Fixture missing expense ratio |
| Page contains navigation/footer noise | Bad retrieval chunks | Clean before section chunking | Fixture with page chrome |
| One fund fails ingestion | Full job failure | Continue other funds and report failure | Mock mixed fetch results |
| Output directory missing | Write failure | Create directory | Ingest into temp path |

## Chunking and Embedding Edge Cases

| Edge Case | Risk | Expected Handling | Test Scenario |
|---|---|---|---|
| Empty parsed field | Low-value chunk | Skip field chunk | Field value `None` |
| Long holdings text | Poor retrieval | Split or normalize holdings chunks | Large holdings fixture |
| Long overview text | Oversized context | Split on semantic anchors and token bounds | Long overview fixture |
| Embedding provider returns wrong count | Corrupt indexing | Raise provider error | Mock count mismatch |
| Embedding dimension mismatch | Chroma incompatibility | Raise provider error and rebuild collection when model changes | Mock wrong dimension |
| Python runtime differs from old Node vectors | Mixed vector space | Rebuild Chroma after migration | Re-index all funds |
| Embedding failure for one fund | Partial index risk | Report failure and avoid replacing with incomplete chunks | Mock provider failure |

## Chroma and Retrieval Edge Cases

| Edge Case | Risk | Expected Handling | Test Scenario |
|---|---|---|---|
| Chroma unavailable during indexing | Refresh fails | Keep previous indexed data and report failure | Invalid `CHROMA_URL` |
| Chroma unavailable during chat | Empty/failed retrieval | Return controlled error or unavailable; do not call Groq with no evidence | Stop Chroma |
| Collection missing | No evidence | Create during ingestion; chat returns unavailable until indexed | Clear collection |
| Chunk lacks `fundId` metadata | Filter cannot be enforced | Reject or ignore malformed evidence | Seed bad metadata |
| Chroma has unsupported fund chunks | Scope leak | Query only with resolved SQLite fund IDs | Seed unsupported chunk |
| Retrieval returns no chunks | Hallucination risk | Return unavailable; do not call Groq | Empty collection |
| Stale chunks remain after fund removal | Removed fund exposure | Resolver must require active SQLite fund | Remove fund from SQLite |

## API Edge Cases

| Edge Case | Risk | Expected Handling | Test Scenario |
|---|---|---|---|
| `GET /health` called with missing optional services | Misleading status | Return API status and avoid deep dependency claims unless checked | Unit test health |
| `GET /funds` with missing SQLite | 500 leak | Return controlled error without stack trace | Bad metadata path |
| Invalid chat payload | Runtime crash | Return 422 validation error | Missing message |
| Ambiguous fund reference | Wrong fund answer | Return clarification options | "small cap fund" |
| `selectedFundId` unsupported | Scope bypass | Return unsupported/unavailable | Unknown selected ID |
| Groq timeout | Bad user experience | Return controlled error; do not expose stack trace | Mock timeout |
| Groq answer includes advice | Safety leak | Output validator blocks or regenerates | Mock "you should invest" |

## UI-Flexible Edge Cases

| Edge Case | Risk | Expected Handling | Test Scenario |
|---|---|---|---|
| No UI exists yet | Product still needs testing | Use OpenAPI docs, curl, and pytest | Run API tests |
| Future UI omits source display | Auditability loss | API still returns sources; UI acceptance must require rendering them | Contract test |
| Future UI sends duplicate requests | Chroma/Groq load | Backend should be idempotent/read-only for chat | Concurrent API test |
| Future UI collects sensitive data | Product scope violation | UI requirements must prohibit collection; backend refuses sensitive requests | Sensitive-data prompt |

## Operational Edge Cases

| Edge Case | Risk | Expected Handling | Test Scenario |
|---|---|---|---|
| GitHub Actions cannot install dependencies | Ingestion fails | Fail workflow clearly | CI install failure |
| Generated data ignored by git | Ingestion changes not committed | Align workflow with `.gitignore` policy | Dry-run git add behavior |
| Ingestion runs while chat queries Chroma | Temporary partial visibility | Delete/upsert per fund and tolerate missing chunks | Concurrent integration test |
| Secrets accidentally logged | Sensitive leak | Do not log API keys or personal identifiers | Log inspection |

## Acceptance Checklist

- Unsupported funds never trigger web search or global Chroma search.
- Retrieval is always filtered by active tracked `fundId`.
- Missing source facts produce unavailable, not guessed answers.
- Chroma is updated only by ingestion.
- Chat endpoints do not write SQLite or Chroma.
- Every Chroma chunk has fund, source, chunk, parser, and embedding metadata.
- Disallowed financial advice prompts are refused before answer generation.
- API contracts remain UI-agnostic.
