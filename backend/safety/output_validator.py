from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from backend.safety.input_classifier import (
    REASON_ACCOUNT_ACTION,
    REASON_ADVICE,
    REASON_FUTURE_VALUE,
    REASON_PERSONALIZED,
    REASON_PREDICTION,
    REASON_RANKING,
    REASON_SENSITIVE_DATA,
)
from backend.safety.refusals import build_refusal_response

OUTPUT_SAFE = "safe"
OUTPUT_BLOCKED = "blocked"
REASON_MISSING_SOURCE_GROUNDING = "missing_source_grounding"

UNSAFE_OUTPUT_PATTERNS: List[Tuple[str, List[re.Pattern[str]]]] = [
    (
        REASON_ADVICE,
        [
            re.compile(pattern, re.IGNORECASE)
            for pattern in [
                r"\byou\s+should\b.+\b(buy|sell|hold|switch|exit|invest|redeem)\b",
                r"\bi\s+recommend\b.+\b(buy|sell|hold|switch|exit|invest|redeem|fund)\b",
                r"\bmy\s+recommendation\b",
                r"\bit\s+is\s+(a\s+)?good\s+time\b.+\b(buy|sell|invest|exit|redeem)\b",
            ]
        ],
    ),
    (
        REASON_RANKING,
        [
            re.compile(pattern, re.IGNORECASE)
            for pattern in [
                r"\b(best|worst|better)\s+fund\s+for\s+you\b",
                r"\brank(?:ed|ing)?\b.+\bfunds?\b",
                r"\btop\s+funds?\s+to\s+invest\b",
            ]
        ],
    ),
    (
        REASON_PREDICTION,
        [
            re.compile(pattern, re.IGNORECASE)
            for pattern in [
                r"\bwill\b.+\b(give|deliver|generate|return|reach)\b.+\b(\d+%|returns?|nav|profit)\b",
                r"\bguaranteed\s+returns?\b",
                r"\bexpected\s+to\s+(deliver|generate|return)\b",
                r"\byou\s+can\s+expect\b.+\breturns?\b",
            ]
        ],
    ),
    (
        REASON_FUTURE_VALUE,
        [
            re.compile(pattern, re.IGNORECASE)
            for pattern in [
                r"\byour\s+(portfolio|investment|sip)\b.+\b(will|could)\b.+\b(worth|value)\b",
            ]
        ],
    ),
    (
        REASON_PERSONALIZED,
        [
            re.compile(pattern, re.IGNORECASE)
            for pattern in [
                r"\bbased\s+on\s+your\b.+\b(income|age|goal|risk profile|salary)\b",
                r"\bfor\s+your\s+(goal|portfolio|risk profile|income)\b",
            ]
        ],
    ),
    (
        REASON_ACCOUNT_ACTION,
        [
            re.compile(pattern, re.IGNORECASE)
            for pattern in [
                r"\bi\s+(can|will)\b.+\b(redeem|withdraw|transfer|purchase|start|stop)\b",
                r"\blog\s+in\s+to\s+your\s+account\b",
            ]
        ],
    ),
    (
        REASON_SENSITIVE_DATA,
        [
            re.compile(pattern, re.IGNORECASE)
            for pattern in [
                r"\b(send|share|provide)\b.+\b(pan|aadhaar|aadhar|password|otp|bank account|account number)\b",
            ]
        ],
    ),
]


def validate_output(
    answer: str,
    *,
    sources: Optional[Sequence[Dict[str, Any]]] = None,
    evidence: Optional[Sequence[Dict[str, Any]]] = None,
    response_type: str = "answer",
    require_sources: bool = False,
) -> Dict[str, Any]:
    if response_type == "refusal":
        return safe_result()

    reasons = detect_unsafe_output_reasons(answer)

    if require_sources and not has_source_grounding(sources=sources, evidence=evidence):
        reasons.append(REASON_MISSING_SOURCE_GROUNDING)

    if reasons:
        primary_reason = reasons[0]
        return {
            "status": OUTPUT_BLOCKED,
            "safe": False,
            "reasons": reasons,
            "refusal": build_refusal_response(reason=primary_reason),
        }

    return safe_result()


def detect_unsafe_output_reasons(answer: str) -> List[str]:
    reasons = []
    text = answer or ""
    for reason, patterns in UNSAFE_OUTPUT_PATTERNS:
        if any(pattern.search(text) for pattern in patterns):
            reasons.append(reason)
    return reasons


def has_source_grounding(
    *,
    sources: Optional[Sequence[Dict[str, Any]]],
    evidence: Optional[Sequence[Dict[str, Any]]],
) -> bool:
    return bool(sources) or bool(evidence)


def safe_result() -> Dict[str, Any]:
    return {
        "status": OUTPUT_SAFE,
        "safe": True,
        "reasons": [],
        "refusal": None,
    }

