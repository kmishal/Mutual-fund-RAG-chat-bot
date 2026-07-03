from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional


FUND_STATUSES = {"ACTIVE": "active", "INACTIVE": "inactive"}
SOURCE_TYPES = {"GROWW": "groww"}

FUND_FIELDS = [
    "category",
    "riskLevel",
    "nav",
    "expenseRatio",
    "exitLoad",
    "fundManager",
    "benchmark",
    "taxCategory",
    "lockInRules",
    "topHoldings",
    "schemeDetails",
]


@dataclass(frozen=True)
class Fund:
    id: str
    name: str
    aliases: List[str]
    sourceType: str
    sourceUrl: str
    status: str

    @classmethod
    def from_mapping(cls, value: Dict[str, Any]) -> "Fund":
        return cls(
            id=value["id"],
            name=value["name"],
            aliases=list(value.get("aliases") or []),
            sourceType=value["sourceType"],
            sourceUrl=value["sourceUrl"],
            status=value["status"],
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class FetchResult:
    ok: bool
    sourceUrl: str
    status: Optional[int]
    fetchedAt: str
    html: Optional[str]
    error: Optional[str]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

