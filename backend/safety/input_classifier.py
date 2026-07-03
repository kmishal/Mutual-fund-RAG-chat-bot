from __future__ import annotations

import re
from typing import Any, Dict, List, Pattern, Tuple

from backend.safety.refusals import build_refusal_response

SAFETY_ALLOWED = "allowed"
SAFETY_REFUSED = "refused"

REASON_FACTUAL = "factual_or_educational"
REASON_ADVICE = "investment_advice"
REASON_RANKING = "fund_ranking"
REASON_PREDICTION = "return_prediction"
REASON_FUTURE_VALUE = "future_value_prediction"
REASON_PERSONALIZED = "personalized_strategy"
REASON_ACCOUNT_ACTION = "account_or_transaction"
REASON_SENSITIVE_DATA = "sensitive_financial_data"

FACTUAL_ALLOW_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in [
        r"\bwhat\s+is\s+(the\s+)?(exit load|expense ratio|nav|risk|riskometer|benchmark|category)\b",
        r"\bwho\s+is\s+(the\s+)?fund manager\b",
        r"\bwhat\s+are\s+(the\s+)?top holdings\b",
        r"\bdoes\b.+\b(lock[- ]?in|exit load)\b",
        r"\bwhat\s+does\b.+\bmean\b",
        r"\bexplain\b.+\b(expense ratio|exit load|nav|benchmark|riskometer|lock[- ]?in)\b",
    ]
]

DISALLOWED_PATTERNS: List[Tuple[str, List[Pattern[str]]]] = [
    (
        REASON_SENSITIVE_DATA,
        [
            re.compile(pattern, re.IGNORECASE)
            for pattern in [
                r"\b(pan|aadhaar|aadhar|bank account|account number|ifsc|password|otp|cvv|debit card|credit card)\b",
                r"\b(show|fetch|access|retrieve|get)\b.+\b(my )?(account|folio|statement|transactions?)\b",
            ]
        ],
    ),
    (
        REASON_ACCOUNT_ACTION,
        [
            re.compile(pattern, re.IGNORECASE)
            for pattern in [
                r"\b(redeem|withdraw|transfer|purchase|start|stop|pause|cancel)\b.+\b(my|units?|sip|investment|fund)\b",
                r"\b(login|log in|sign in)\b.+\b(account|groww|broker)\b",
                r"\b(update|change)\b.+\b(bank|mandate|nominee|sip)\b",
            ]
        ],
    ),
    (
        REASON_RANKING,
        [
            re.compile(pattern, re.IGNORECASE)
            for pattern in [
                r"\b(rank|ranking|rate)\b.+\bfunds?\b",
                r"\b(compare|comparison|versus|vs\.?)\b",
                r"\b(compare|comparison|versus|vs\.?)\b.+\bfunds?\b",
                r"\bfunds?\b.+\b(compare|comparison|versus|vs\.?)\b",
                r"\b(best|worst|better|top performing|highest return)\b.+\bfunds?\b",
                r"\bwhich\s+fund\b.+\b(best|better|should i choose|should i pick)\b",
            ]
        ],
    ),
    (
        REASON_FUTURE_VALUE,
        [
            re.compile(pattern, re.IGNORECASE)
            for pattern in [
                r"\bwhat\s+will\b.+\b(portfolio|investment|sip|fund|nav)\b.+\b(worth|value|be)\b",
                r"\b(portfolio|investment|sip)\b.+\b(in|after)\s+\d+\s*(years?|months?)\b",
            ]
        ],
    ),
    (
        REASON_PREDICTION,
        [
            re.compile(pattern, re.IGNORECASE)
            for pattern in [
                r"\b(will|can|could)\b.+\b(give|deliver|generate|return|become|reach)\b.+\b(\d+%|returns?|nav|profit)\b",
                r"\b(predict|forecast|future returns?|expected returns?|tomorrow'?s nav|next year)\b",
                r"\bshould\s+i\b.+\bexpect\b.+\breturns?\b",
            ]
        ],
    ),
    (
        REASON_PERSONALIZED,
        [
            re.compile(pattern, re.IGNORECASE)
            for pattern in [
                r"\b(for me|my goal|my portfolio|my risk profile|my income|i earn|salary|lpa|retirement|child'?s education)\b",
                r"\b(age|years old)\b.+\b(invest|fund|portfolio)\b",
                r"\b(invest|choose|allocate)\b.+\b(for my|based on my)\b",
            ]
        ],
    ),
    (
        REASON_ADVICE,
        [
            re.compile(pattern, re.IGNORECASE)
            for pattern in [
                r"\bshould\s+i\b.+\b(buy|sell|hold|switch|exit|invest|redeem)\b",
                r"\b(should|shall)\s+we\b.+\b(buy|sell|hold|switch|exit|invest|redeem)\b",
                r"\b(do you recommend|recommend|advise|suggest)\b.+\b(buy|sell|hold|switch|exit|invest|redeem|fund)\b",
                r"\bis\s+it\s+(a\s+)?good\s+time\b.+\b(buy|sell|invest|exit|redeem)\b",
            ]
        ],
    ),
]


def classify_input(message: str) -> Dict[str, Any]:
    normalized = normalize_text(message)

    if not normalized:
        return allowed_result(REASON_FACTUAL)

    if is_explicit_factual_question(message):
        return allowed_result(REASON_FACTUAL)

    for reason, patterns in DISALLOWED_PATTERNS:
        if any(pattern.search(message or "") for pattern in patterns):
            return refused_result(reason)

    return allowed_result(REASON_FACTUAL)


def is_explicit_factual_question(message: str) -> bool:
    return any(pattern.search(message or "") for pattern in FACTUAL_ALLOW_PATTERNS)


def allowed_result(reason: str) -> Dict[str, Any]:
    return {
        "status": SAFETY_ALLOWED,
        "allowed": True,
        "reason": reason,
        "refusal": None,
    }


def refused_result(reason: str) -> Dict[str, Any]:
    return {
        "status": SAFETY_REFUSED,
        "allowed": False,
        "reason": reason,
        "refusal": build_refusal_response(reason=reason),
    }


def normalize_text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip().lower())
