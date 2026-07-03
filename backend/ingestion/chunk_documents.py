from __future__ import annotations

import hashlib
import re
from typing import Any, Dict, Iterable, List, Optional

DEFAULT_PARSER_VERSION = "groww-parser-v1"
DEFAULT_SOURCE_TYPE = "groww"
DEFAULT_STATUS = "active"

FIELD_LABELS = {
    "category": "Category",
    "riskLevel": "Risk Level",
    "nav": "NAV",
    "expenseRatio": "Expense Ratio",
    "exitLoad": "Exit Load",
    "fundManager": "Fund Manager",
    "benchmark": "Benchmark",
    "taxCategory": "Tax Category",
    "lockInRules": "Lock-in Rules",
    "topHoldings": "Top Holdings",
    "schemeDetails": "Scheme Details",
}
FIELD_ORDER = list(FIELD_LABELS.keys())
OVERVIEW_MAX_TOKENS = 700
OVERVIEW_OVERLAP_TOKENS = 100
HOLDINGS_GROUP_SIZE = 10
LOW_VALUE_PATTERNS = [
    re.compile(r"^stocksinvest in stocks", re.IGNORECASE),
    re.compile(r"^invest in stocks", re.IGNORECASE),
    re.compile(r"^track returns", re.IGNORECASE),
    re.compile(r"^download app", re.IGNORECASE),
]
SECTION_ANCHORS = [
    ("about", ["About {fundName}", "{fundName} Direct Growth"]),
    ("scheme_details", ["Investment Objective", "Scheme details", "Scheme Information"]),
    ("benchmark", ["Fund benchmark", "Benchmark"]),
    ("fund_management", ["Fund management", "Fund manager", "Current Fund Manager"]),
    ("exit_load", ["Exit load", "Exit load, stamp duty and tax"]),
    ("tax_implications", ["Tax implication", "Tax implications", "Tax category"]),
    ("holdings", ["Holdings", "Top holdings"]),
    ("minimum_investments", ["Minimum investments", "Minimum investment"]),
    ("returns", ["Returns", "Past returns"]),
]


def chunk_parsed_document(parsed_document: Dict[str, Any], *, fund: Optional[Dict[str, Any]] = None, parser_version: str = DEFAULT_PARSER_VERSION) -> List[Dict[str, Any]]:
    validate_parsed_document(parsed_document)
    fund = fund or {}
    base_metadata = {
        "fundId": parsed_document["fundId"],
        "fundName": parsed_document["fundName"],
        "sourceUrl": parsed_document["sourceUrl"],
        "sourceType": parsed_document.get("sourceType") or fund.get("sourceType") or DEFAULT_SOURCE_TYPE,
        "fetchedAt": parsed_document["fetchedAt"],
        "parserVersion": parser_version,
        "status": fund.get("status") or parsed_document.get("status") or DEFAULT_STATUS,
    }
    return [
        *create_field_chunks(parsed_document.get("fields") or {}, base_metadata),
        *create_overview_chunks(parsed_document.get("textSections") or [], base_metadata),
    ]


def create_field_chunks(fields: Dict[str, Any], base_metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
    chunks = []
    for field_name in FIELD_ORDER:
        value = normalize_text(fields.get(field_name))
        if not value:
            continue
        if field_name == "topHoldings":
            chunks.extend(create_holdings_chunks(value, base_metadata))
            continue
        chunks.append(
            build_chunk(
                **base_metadata,
                chunkId=f"{base_metadata['fundId']}_field_{field_name}",
                chunkType="field",
                fieldName=field_name,
                sectionName=None,
                sequenceNumber=1,
                text=build_field_text(base_metadata["fundName"], field_name, value),
            )
        )
    return chunks


def create_holdings_chunks(value: str, base_metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
    entries = extract_holding_entries(value)
    groups: Iterable[Any] = group_items(entries, HOLDINGS_GROUP_SIZE) if entries else split_text_by_approx_tokens(value, 120, 0)
    chunks = []
    for index, group in enumerate(groups):
        sequence_number = index + 1
        value_text = "\n".join(group) if isinstance(group, list) else str(group)
        suffix = "" if sequence_number == 1 else f"_{pad_sequence(sequence_number)}"
        chunks.append(
            build_chunk(
                **base_metadata,
                chunkId=f"{base_metadata['fundId']}_field_topHoldings{suffix}",
                chunkType="field",
                chunkSubtype="holdings",
                fieldName="topHoldings",
                sectionName=None,
                sequenceNumber=sequence_number,
                text=build_field_text(base_metadata["fundName"], "topHoldings", value_text),
            )
        )
    return chunks


def create_overview_chunks(text_sections: List[Dict[str, Any]], base_metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
    chunks = []
    for text_section in text_sections:
        raw_text = normalize_text(text_section.get("text"))
        if not raw_text:
            continue
        cleaned_text = clean_overview_text(raw_text, base_metadata["fundName"])
        semantic_sections = extract_semantic_sections(cleaned_text, base_metadata["fundName"])
        sections = semantic_sections or [
            {
                "sectionName": normalize_section_name(text_section.get("section") or "overview"),
                "text": cleaned_text,
            }
        ]
        for section in sections:
            if not is_useful_overview_text(section["text"], base_metadata["fundName"]):
                continue
            parts = split_text_by_approx_tokens(
                section["text"], OVERVIEW_MAX_TOKENS, OVERVIEW_OVERLAP_TOKENS
            )
            for index, part in enumerate(parts):
                sequence_number = index + 1
                section_name = normalize_section_name(section["sectionName"])
                chunks.append(
                    build_chunk(
                        **base_metadata,
                        chunkId=f"{base_metadata['fundId']}_section_{section_name}_{pad_sequence(sequence_number)}",
                        chunkType="section",
                        fieldName=None,
                        sectionName=section_name,
                        sequenceNumber=sequence_number,
                        text=build_section_text(base_metadata["fundName"], section_name, part),
                    )
                )
    return chunks


def build_chunk(**kwargs: Any) -> Dict[str, Any]:
    text = normalize_text(kwargs["text"])
    return {
        "id": kwargs["chunkId"],
        "chunkId": kwargs["chunkId"],
        "fundId": kwargs["fundId"],
        "fundName": kwargs["fundName"],
        "sourceUrl": kwargs["sourceUrl"],
        "sourceType": kwargs["sourceType"],
        "fetchedAt": kwargs["fetchedAt"],
        "parserVersion": kwargs["parserVersion"],
        "status": kwargs["status"],
        "chunkType": kwargs["chunkType"],
        "chunkSubtype": kwargs.get("chunkSubtype"),
        "fieldName": kwargs.get("fieldName"),
        "sectionName": kwargs.get("sectionName"),
        "sequenceNumber": kwargs["sequenceNumber"],
        "text": text,
        "embeddingText": text,
        "textHash": hash_text(text),
    }


def build_field_text(fund_name: str, field_name: str, value: str) -> str:
    return "\n".join(
        [
            f"Fund: {fund_name}",
            f"Field: {FIELD_LABELS.get(field_name) or titleize(field_name)}",
            f"Value: {value}",
            "Source: Groww",
        ]
    )


def build_section_text(fund_name: str, section_name: str, value: str) -> str:
    return "\n".join(
        [
            f"Fund: {fund_name}",
            f"Section: {titleize(section_name)}",
            f"Content: {value}",
            "Source: Groww",
        ]
    )


def clean_overview_text(text: str, fund_name: str) -> str:
    normalized = normalize_text(text)
    start_index = find_first_meaningful_index(normalized, fund_name)
    trimmed = normalized[start_index:] if start_index > 0 else normalized
    trimmed = re.sub(r"StocksInvest in Stocks.*?(?=About|Investment Objective|NAV:)", " ", trimmed, flags=re.IGNORECASE)
    trimmed = re.sub(r"Download App|Open Demat Account|Get started", " ", trimmed, flags=re.IGNORECASE)
    trimmed = re.sub(r"\bSee All\b", " ", trimmed, flags=re.IGNORECASE)
    return normalize_text(trimmed)


def extract_semantic_sections(text: str, fund_name: str) -> List[Dict[str, str]]:
    anchors = []
    for section_name, labels in SECTION_ANCHORS:
        index = find_anchor_index(text, labels, fund_name)
        if index >= 0:
            anchors.append({"sectionName": section_name, "index": index})
    anchors.sort(key=lambda item: item["index"])
    unique = []
    for anchor in anchors:
        if not unique or anchor["index"] - unique[-1]["index"] > 20:
            unique.append(anchor)
    sections = []
    for index, anchor in enumerate(unique):
        next_anchor = unique[index + 1] if index + 1 < len(unique) else None
        section_text = normalize_text(text[anchor["index"] : next_anchor["index"] if next_anchor else None])
        if section_text:
            sections.append({"sectionName": anchor["sectionName"], "text": section_text})
    return sections


def extract_holding_entries(value: str) -> List[str]:
    normalized = normalize_text(value)
    normalized = re.sub(r"%([A-Z])", r"%; \1", normalized)
    normalized = re.sub(r"(Equity|Debt|Cash)(\d)", r"\1 \2", normalized, flags=re.IGNORECASE)
    segments = [normalize_text(segment) for segment in normalized.split(";") if normalize_text(segment)]
    if len(segments) >= 3:
        grouped = []
        for index in range(0, len(segments) - 2, 3):
            allocation_segment = segments[index + 2]
            if not re.search(r"\d+(?:\.\d+)?%", allocation_segment):
                return split_holdings_by_percent(normalized)
            grouped.append(f"{segments[index]}; {segments[index + 1]}; {allocation_segment}")
        if grouped:
            return grouped
    return split_holdings_by_percent(normalized)


def split_holdings_by_percent(value: str) -> List[str]:
    return [
        normalize_text(re.sub(r"^;\s*", "", entry))
        for entry in re.findall(r"[^%]+?\d+(?:\.\d+)?%", normalize_text(value))
        if normalize_text(entry)
    ]


def split_text_by_approx_tokens(text: str, max_tokens: int, overlap_tokens: int) -> List[str]:
    normalized = normalize_text(text)
    if count_tokens(normalized) <= max_tokens:
        return [normalized] if normalized else []
    sentences = [normalize_text(sentence) for sentence in re.split(r"(?<=[.!?;])\s+", normalized) if normalize_text(sentence)]
    if len(sentences) <= 1:
        return split_words_by_approx_tokens(normalized, max_tokens, overlap_tokens)
    chunks: List[str] = []
    current: List[str] = []
    current_tokens = 0
    for sentence in sentences:
        sentence_tokens = count_tokens(sentence)
        if current and current_tokens + sentence_tokens > max_tokens:
            joined = " ".join(current)
            chunks.append(joined)
            overlap = get_overlap_text(joined, overlap_tokens)
            current = [overlap] if overlap else []
            current_tokens = count_tokens(overlap)
        current.append(sentence)
        current_tokens += sentence_tokens
    if current:
        chunks.append(" ".join(current))
    return [normalize_text(chunk) for chunk in chunks if normalize_text(chunk)]


def get_overlap_text(text: str, overlap_tokens: int) -> str:
    if not overlap_tokens:
        return ""
    tokens = [token for token in text.split() if token]
    return " ".join(tokens[max(0, len(tokens) - overlap_tokens) :])


def split_words_by_approx_tokens(text: str, max_tokens: int, overlap_tokens: int) -> List[str]:
    tokens = [token for token in normalize_text(text).split() if token]
    step = max(1, max_tokens - overlap_tokens)
    return [" ".join(tokens[index : index + max_tokens]) for index in range(0, len(tokens), step)]


def group_items(items: List[str], group_size: int) -> List[List[str]]:
    return [items[index : index + group_size] for index in range(0, len(items), group_size)]


def find_first_meaningful_index(text: str, fund_name: str) -> int:
    labels = [
        f"About {fund_name}",
        f"{fund_name} Direct Growth",
        fund_name,
        "Investment Objective",
        "Fund benchmark",
        "NAV:",
    ]
    return min((index for index in (index_of_insensitive(text, label) for label in labels) if index >= 0), default=-1)


def find_anchor_index(text: str, labels: List[str], fund_name: str) -> int:
    return min(
        (
            index
            for index in (
                index_of_insensitive(text, label.replace("{fundName}", fund_name))
                for label in labels
            )
            if index >= 0
        ),
        default=-1,
    )


def is_useful_overview_text(text: str, fund_name: str) -> bool:
    normalized = normalize_text(text)
    if len(normalized) < 40:
        return False
    if any(pattern.search(normalized) for pattern in LOW_VALUE_PATTERNS):
        return False
    return bool(
        re.search(re.escape(fund_name), normalized, re.IGNORECASE)
        or re.search(r"mutual fund|scheme|expense|benchmark|holdings|manager|risk|nav|tax|load", normalized, re.IGNORECASE)
    )


def normalize_text(value: Any) -> str:
    return re.sub(r"[ \t\r\f\v]+", " ", str(value or "").replace("\u00a0", " ")).strip()


def normalize_section_name(value: Any) -> str:
    normalized = re.sub(r"[^a-z0-9]+", "_", str(value or "section").strip().lower())
    return normalized.strip("_")


def titleize(value: Any) -> str:
    return " ".join(part.capitalize() for part in normalize_section_name(value).split("_") if part)


def pad_sequence(value: int) -> str:
    return str(value).zfill(3)


def count_tokens(value: Any) -> int:
    return len([token for token in str(value or "").split() if token])


def hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf8")).hexdigest()


def index_of_insensitive(text: str, search_value: str) -> int:
    return text.lower().find(str(search_value or "").lower())


def validate_parsed_document(parsed_document: Dict[str, Any]) -> None:
    if not isinstance(parsed_document, dict):
        raise TypeError("Parsed document must be an object")
    for field in ["fundId", "fundName", "sourceUrl", "fetchedAt"]:
        if not parsed_document.get(field):
            raise TypeError(f"Parsed document is missing {field}")

