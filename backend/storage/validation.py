from __future__ import annotations

from typing import Any, Dict, Iterable, List
from urllib.parse import urlparse

from backend.types import FUND_STATUSES, SOURCE_TYPES

GROWW_MUTUAL_FUND_ORIGIN = "https://groww.in"
GROWW_MUTUAL_FUND_PATH_PREFIX = "/mutual-funds/"


class FundRegistryValidationError(ValueError):
    def __init__(self, errors: Iterable[str]):
        self.errors = list(errors)
        super().__init__("; ".join(self.errors))


def validate_fund_registry(funds: Any) -> List[Dict[str, Any]]:
    errors: List[str] = []
    ids = set()
    source_urls = set()

    if not isinstance(funds, list):
        raise FundRegistryValidationError(["Fund registry must be an array."])

    for index, fund in enumerate(funds):
        label = fund.get("id") if isinstance(fund, dict) else f"fund at index {index}"

        if not isinstance(fund, dict):
            errors.append(f"Invalid fund record at index {index}.")
            continue

        fund_id = fund.get("id")
        if not is_non_empty_string(fund_id):
            errors.append(f"{label}: id is required.")
        elif fund_id in ids:
            errors.append(f"{label}: duplicate fund id.")
        else:
            ids.add(fund_id)

        if not is_non_empty_string(fund.get("name")):
            errors.append(f"{label}: name is required.")

        aliases = fund.get("aliases")
        if not isinstance(aliases, list):
            errors.append(f"{label}: aliases must be an array.")
        elif not all(is_non_empty_string(alias) for alias in aliases):
            errors.append(f"{label}: aliases must contain only non-empty strings.")

        if fund.get("sourceType") != SOURCE_TYPES["GROWW"]:
            errors.append(f"{label}: sourceType must be {SOURCE_TYPES['GROWW']}.")

        source_url = fund.get("sourceUrl")
        if not is_valid_groww_mutual_fund_url(source_url):
            errors.append(f"{label}: sourceUrl must be an approved Groww mutual fund URL.")
        elif source_url in source_urls:
            errors.append(f"{label}: duplicate source URL.")
        else:
            source_urls.add(source_url)

        if fund.get("status") not in FUND_STATUSES.values():
            errors.append(f"{label}: status must be active or inactive.")

    if errors:
        raise FundRegistryValidationError(errors)

    return funds


def is_valid_groww_mutual_fund_url(value: Any) -> bool:
    if not is_non_empty_string(value):
        return False

    parsed = urlparse(value)
    origin = f"{parsed.scheme}://{parsed.netloc}"
    return (
        origin == GROWW_MUTUAL_FUND_ORIGIN
        and parsed.path.startswith(GROWW_MUTUAL_FUND_PATH_PREFIX)
    )


def is_non_empty_string(value: Any) -> bool:
    return isinstance(value, str) and len(value.strip()) > 0

