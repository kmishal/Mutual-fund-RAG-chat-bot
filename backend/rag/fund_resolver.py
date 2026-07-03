from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set

RESOLUTION_RESOLVED = "resolved"
RESOLUTION_CLARIFICATION = "clarification"
RESOLUTION_UNSUPPORTED = "unsupported"

COMMON_QUERY_TERMS = {
    "a",
    "about",
    "all",
    "and",
    "any",
    "are",
    "as",
    "at",
    "benchmark",
    "category",
    "does",
    "exit",
    "expense",
    "field",
    "for",
    "from",
    "fund",
    "growth",
    "have",
    "holdings",
    "in",
    "is",
    "level",
    "load",
    "lock",
    "manager",
    "me",
    "mutual",
    "nav",
    "of",
    "period",
    "ratio",
    "risk",
    "scheme",
    "show",
    "tax",
    "tell",
    "the",
    "this",
    "to",
    "top",
    "what",
    "which",
    "who",
}


def resolve_fund(
    message: str,
    funds: Sequence[Dict[str, Any]],
    *,
    selected_fund_id: Optional[str] = None,
) -> Dict[str, Any]:
    active_funds = [fund for fund in funds if fund.get("status") == "active"]

    if selected_fund_id:
        selected = find_fund_by_id(active_funds, selected_fund_id)
        if selected:
            return resolved_result(selected, "selectedFundId")
        return unsupported_result("selected_fund_not_tracked")

    exact_matches = find_exact_mentions(message, active_funds)
    if len(exact_matches) == 1:
        return resolved_result(exact_matches[0], "exact_or_alias")
    if len(exact_matches) > 1:
        return clarification_result(exact_matches, "multiple_fund_mentions")

    partial_matches = find_partial_matches(message, active_funds)
    if len(partial_matches) == 1:
        return resolved_result(partial_matches[0], "partial")
    if len(partial_matches) > 1:
        return clarification_result(partial_matches, "ambiguous_partial")

    return unsupported_result("no_tracked_fund_match")


def find_fund_by_id(
    funds: Sequence[Dict[str, Any]], fund_id: str
) -> Optional[Dict[str, Any]]:
    normalized_id = normalize_text(fund_id)
    for fund in funds:
        if normalize_text(fund.get("id")) == normalized_id:
            return fund
    return None


def find_exact_mentions(
    message: str, funds: Sequence[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    normalized_message = f" {normalize_text(message)} "
    matches = []

    for fund in funds:
        labels = build_labels(fund)
        if any(f" {label} " in normalized_message for label in labels):
            matches.append(fund)

    return sorted_unique_funds(matches)


def find_partial_matches(
    message: str, funds: Sequence[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    query_terms = meaningful_query_terms(message)
    if not is_conservative_partial_query(query_terms):
        return []

    matches = []
    for fund in funds:
        label_term_sets = [set(tokenize(label)) for label in build_labels(fund)]
        if any(query_terms.issubset(label_terms) for label_terms in label_term_sets):
            matches.append(fund)

    return sorted_unique_funds(matches)


def build_labels(fund: Dict[str, Any]) -> List[str]:
    raw_labels = [fund.get("id", ""), fund.get("name", ""), *(fund.get("aliases") or [])]
    return [label for label in (normalize_text(raw_label) for raw_label in raw_labels) if label]


def meaningful_query_terms(message: str) -> Set[str]:
    return {
        token
        for token in tokenize(message)
        if token not in COMMON_QUERY_TERMS and len(token) > 1
    }


def is_conservative_partial_query(query_terms: Set[str]) -> bool:
    if len(query_terms) >= 2:
        return True
    if len(query_terms) == 1:
        term = next(iter(query_terms))
        return len(term) >= 4
    return False


def tokenize(value: Any) -> List[str]:
    return normalize_text(value).split()


def normalize_text(value: Any) -> str:
    normalized = str(value or "").lower()
    normalized = normalized.replace("&", " and ")
    normalized = re.sub(r"\bmulticap\b", "multi cap", normalized)
    normalized = re.sub(r"\bmidcap\b", "mid cap", normalized)
    normalized = re.sub(r"\bflexicap\b", "flexi cap", normalized)
    normalized = re.sub(r"\bwhiteoak\b", "white oak", normalized)
    normalized = re.sub(r"[^a-z0-9]+", " ", normalized)
    return re.sub(r"\s+", " ", normalized).strip()


def sorted_unique_funds(funds: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    by_id = {fund["id"]: fund for fund in funds}
    return [by_id[fund_id] for fund_id in sorted(by_id)]


def fund_option(fund: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": fund["id"],
        "name": fund["name"],
        "aliases": fund.get("aliases") or [],
    }


def resolved_result(fund: Dict[str, Any], reason: str) -> Dict[str, Any]:
    return {
        "status": RESOLUTION_RESOLVED,
        "reason": reason,
        "fund": fund,
        "fundId": fund["id"],
        "options": [],
    }


def clarification_result(
    matches: Sequence[Dict[str, Any]], reason: str
) -> Dict[str, Any]:
    return {
        "status": RESOLUTION_CLARIFICATION,
        "reason": reason,
        "fund": None,
        "fundId": None,
        "options": [fund_option(fund) for fund in matches],
    }


def unsupported_result(reason: str) -> Dict[str, Any]:
    return {
        "status": RESOLUTION_UNSUPPORTED,
        "reason": reason,
        "fund": None,
        "fundId": None,
        "options": [],
    }

