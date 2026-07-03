from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

DIRECT_FIELD_TERMS = {
    "benchmark": {"benchmark", "index"},
    "category": {"category"},
    "exitLoad": {"exit", "load"},
    "expenseRatio": {"expense", "ratio", "ter"},
    "fundManager": {"manager", "manages", "who"},
    "lockInRules": {"lock", "lockin", "lock-in"},
    "nav": {"nav", "net", "asset", "value"},
    "riskLevel": {"risk", "riskometer", "level"},
    "taxCategory": {"tax", "taxation"},
    "topHoldings": {"holdings", "holding", "top"},
    "schemeDetails": {"objective", "scheme", "details"},
}


def build_context(
    results: Sequence[Dict[str, Any]],
    *,
    query: str = "",
    fund_id: Optional[str] = None,
    max_items: int = 5,
) -> Dict[str, Any]:
    filtered = [
        result
        for result in dedupe_results(results)
        if result.get("text") and metadata_matches_fund(result, fund_id)
    ]
    ranked = rank_results(filtered, query)
    evidence = [to_evidence_item(result) for result in ranked[:max_items]]

    return {
        "evidence": evidence,
        "sources": build_sources(evidence),
    }


def dedupe_results(results: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen = set()
    deduped = []
    for result in results:
        key = result.get("chunkId") or result.get("id") or result.get("text")
        if key in seen:
            continue
        seen.add(key)
        deduped.append(result)
    return deduped


def metadata_matches_fund(result: Dict[str, Any], fund_id: Optional[str]) -> bool:
    if not fund_id:
        return True
    return (result.get("metadata") or {}).get("fundId") == fund_id


def rank_results(results: Sequence[Dict[str, Any]], query: str) -> List[Dict[str, Any]]:
    direct_fields = detect_direct_fields(query)

    def sort_key(result: Dict[str, Any]) -> Tuple[int, float]:
        metadata = result.get("metadata") or {}
        field_name = metadata.get("fieldName")
        chunk_type = metadata.get("chunkType")
        field_boost = 0
        if direct_fields and chunk_type == "field" and field_name in direct_fields:
            field_boost = 2
        elif chunk_type == "field":
            field_boost = 1

        score = result.get("score")
        numeric_score = score if isinstance(score, (int, float)) else 0
        return (-field_boost, -numeric_score)

    return sorted(results, key=sort_key)


def detect_direct_fields(query: str) -> set:
    tokens = set(tokenize(query))
    direct_fields = set()
    for field_name, terms in DIRECT_FIELD_TERMS.items():
        if tokens.intersection(terms):
            direct_fields.add(field_name)
    return direct_fields


def to_evidence_item(result: Dict[str, Any]) -> Dict[str, Any]:
    metadata = result.get("metadata") or {}
    return {
        "chunkId": result.get("chunkId") or result.get("id"),
        "text": result.get("text"),
        "score": result.get("score"),
        "distance": result.get("distance"),
        "fundId": metadata.get("fundId"),
        "fundName": metadata.get("fundName"),
        "sourceUrl": metadata.get("sourceUrl"),
        "sourceType": metadata.get("sourceType"),
        "fetchedAt": metadata.get("fetchedAt"),
        "chunkType": metadata.get("chunkType"),
        "fieldName": metadata.get("fieldName"),
        "sectionName": metadata.get("sectionName"),
    }


def build_sources(evidence: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen = set()
    sources = []
    for item in evidence:
        key = (item.get("fundId"), item.get("sourceUrl"), item.get("fetchedAt"))
        if key in seen:
            continue
        seen.add(key)
        sources.append(
            {
                "fundId": item.get("fundId"),
                "fundName": item.get("fundName"),
                "url": item.get("sourceUrl"),
                "sourceType": item.get("sourceType"),
                "fetchedAt": item.get("fetchedAt"),
            }
        )
    return sources


def tokenize(value: Any) -> List[str]:
    normalized = str(value or "").lower()
    normalized = re.sub(r"lock[- ]?in", "lockin", normalized)
    normalized = re.sub(r"[^a-z0-9]+", " ", normalized)
    return [token for token in normalized.split() if token]
