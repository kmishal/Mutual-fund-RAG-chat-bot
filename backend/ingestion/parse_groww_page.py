from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from bs4 import BeautifulSoup


FIELD_DEFINITIONS = {
    "category": ["category", "fund category"],
    "riskLevel": ["riskometer", "risk level", "risk"],
    "nav": ["nav", "net asset value"],
    "expenseRatio": ["expense ratio", "ter"],
    "exitLoad": ["exit load"],
    "fundManager": ["fund manager", "fund managers", "manager"],
    "benchmark": ["benchmark", "benchmark index"],
    "taxCategory": ["tax category", "taxation", "tax"],
    "lockInRules": ["lock-in", "lock in", "lock-in period", "lock in period"],
    "topHoldings": ["top holdings", "holdings"],
    "schemeDetails": ["scheme details", "scheme information"],
}


def parse_groww_page(
    *, fund: Dict[str, Any], html: str, fetched_at: Optional[str] = None, fetchedAt: Optional[str] = None
) -> Dict[str, Any]:
    soup = BeautifulSoup(html or "", "lxml")
    remove_non_content_elements(soup)
    normalized_text = normalize_text(soup.get_text(" "))
    active_fetched_at = fetched_at or fetchedAt

    return {
        "fundId": fund["id"],
        "fundName": fund["name"],
        "sourceUrl": fund["sourceUrl"],
        "fetchedAt": active_fetched_at,
        "fields": extract_fields(soup, normalized_text, fund),
        "textSections": extract_text_sections(soup, normalized_text),
    }


def extract_fields(soup: BeautifulSoup, normalized_text: str, fund: Dict[str, Any]) -> Dict[str, Optional[str]]:
    fields: Dict[str, Optional[str]] = {}
    for field_key in FIELD_DEFINITIONS:
        value = (
            extract_data_field_value(soup, field_key)
            or extract_groww_text_value(normalized_text, field_key, fund)
            or extract_label_value(soup, field_key)
            or extract_inline_text_value(normalized_text, field_key)
        )
        fields[field_key] = value or None
    return fields


def extract_data_field_value(soup: BeautifulSoup, field_key: str) -> Optional[str]:
    element = soup.select_one(f'[data-mf-field="{field_key}"]')
    return normalize_text(element.get_text(" ")) if element else None


def extract_label_value(soup: BeautifulSoup, field_key: str) -> Optional[str]:
    labels = {normalize_label(label) for label in FIELD_DEFINITIONS[field_key]}
    for element in soup.select("body *"):
        own_parts = [
            text for text in element.find_all(string=True, recursive=False)
        ]
        own_text = normalize_text(" ".join(str(part) for part in own_parts))
        if normalize_label(own_text) not in labels:
            continue

        sibling = element.find_next_sibling()
        if sibling:
            next_text = normalize_text(sibling.get_text(" "))
            if next_text:
                return next_text

        parent_text = normalize_text(element.parent.get_text(" ")) if element.parent else ""
        stripped = strip_label_prefix(parent_text, own_text)
        if stripped:
            return stripped

    return None


def extract_inline_text_value(text: str, field_key: str) -> Optional[str]:
    for label in FIELD_DEFINITIONS[field_key]:
        pattern = re.compile(
            rf"(?:^|[\n|])\s*{re.escape(label)}\s*[:-]?\s*([^\n|]+)",
            re.IGNORECASE,
        )
        match = pattern.search(text)
        if match:
            value = normalize_text(match.group(1))
            if value:
                return value
    return None


def extract_groww_text_value(text: str, field_key: str, fund: Dict[str, Any]) -> Optional[str]:
    if not text:
        return None

    patterns: List[Optional[str]]
    if field_key == "category":
        patterns = [r"Direct Growth is a ([^.]+? Mutual Fund Scheme) launched"]
    elif field_key == "riskLevel":
        patterns = [r"Direct Growth is rated ([^.]+? risk)\."]
    elif field_key == "nav":
        patterns = [
            r"NAV:\s*[^₹R]*(₹[\d,]+(?:\.\d+)?)",
            r"Latest NAV as of [^.]+? is (₹[\d,]+(?:\.\d+)?)",
            r"NAV:\s*[^R]*(Rs\.?\s*[\d,]+(?:\.\d+)?)",
        ]
    elif field_key == "expenseRatio":
        patterns = [r"Expense ratio\s*([\d.]+%)"]
    elif field_key == "exitLoad":
        return clean_exit_load(
            first_match(
                text,
                [
                    r"Exit load, stamp duty and taxExit load(.+?)(?:Stamp duty|Tax implication)",
                    r"Direct Growth is rated [^.]+?\.\s*[^.;]*?(Exit load[^.;]+\.?)",
                ],
            )
        )
    elif field_key == "fundManager":
        patterns = [r"([A-Z][A-Za-z .'-]+?) is the Current Fund Manager of"]
    elif field_key == "benchmark":
        patterns = [r"Fund benchmark(.+?)(?:Scheme Information Document|Fund house)"]
    elif field_key == "taxCategory":
        patterns = [r"Tax implication(.+?)(?:Check past data|Compare similar funds|$)"]
    elif field_key == "lockInRules":
        patterns = [
            r"(lock-?in(?: period)?[^.;]*\.)",
            r"(ELSS[^.;]*(?:lock-?in|tax saver)[^.;]*\.)"
            if "elss" in fund["name"].lower()
            else None,
        ]
    elif field_key == "topHoldings":
        return clean_holdings(
            first_match(
                text,
                [
                    r"Holdings \(\d+\)NameSectorInstrumentsAssets(.+?)(?:See All|Minimum investments)"
                ],
            )
        )
    elif field_key == "schemeDetails":
        patterns = [
            r"Investment Objective(.+?)(?:Fund benchmark|Scheme Information Document)",
            rf"About {re.escape(fund['name'])} Direct Growth(.+?);",
        ]
    else:
        patterns = []

    return first_match(text, patterns)


def first_match(text: str, patterns: List[Optional[str]]) -> Optional[str]:
    for pattern in [pattern for pattern in patterns if pattern]:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            value = normalize_text(match.group(1))
            if value:
                return value
    return None


def clean_exit_load(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    return normalize_text(re.sub(r"^Exit load", "Exit load", value, flags=re.IGNORECASE))


def clean_holdings(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    return re.sub(r"([a-z])([A-Z])", r"\1; \2", normalize_text(value))[:1000]


def extract_text_sections(soup: BeautifulSoup, normalized_text: str) -> List[Dict[str, str]]:
    sections = []
    for section in soup.select("[data-mf-section]"):
        section_id = section.get("data-mf-section") or "section"
        title_element = section.select_one("h1,h2,h3")
        title = normalize_text(title_element.get_text(" ")) if title_element else titleize(section_id)
        text = normalize_text(section.get_text(" "))
        if text:
            sections.append(
                {
                    "section": normalize_section_id(section_id),
                    "title": title,
                    "text": text,
                }
            )

    if not sections and normalized_text:
        sections.append(
            {
                "section": "overview",
                "title": "Fund overview",
                "text": normalized_text,
            }
        )

    return sections


def remove_non_content_elements(soup: BeautifulSoup) -> None:
    for element in soup.select("script, style, noscript, nav, header, footer, svg"):
        element.decompose()


def strip_label_prefix(text: str, label: str) -> str:
    return normalize_text(re.sub(rf"^{re.escape(label)}\s*", "", text, flags=re.IGNORECASE))


def normalize_text(value: Any) -> str:
    return (
        str(value or "")
        .replace("\u00a0", " ")
        .replace("\r", " ")
        .replace("\f", " ")
        .replace("\v", " ")
        .replace("\t", " ")
        .strip()
    )


def normalize_label(value: Any) -> str:
    return re.sub(r"[:-]+$", "", normalize_text(value).lower())


def normalize_section_id(value: Any) -> str:
    normalized = re.sub(r"[^a-z0-9]+", "_", str(value or "section").strip().lower())
    return normalized.strip("_")


def titleize(value: Any) -> str:
    return " ".join(part.capitalize() for part in normalize_section_id(value).split("_") if part)

