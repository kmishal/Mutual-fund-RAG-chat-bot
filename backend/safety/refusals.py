from __future__ import annotations

from typing import Dict, Optional

REFUSAL_MESSAGE = (
    "I can only provide factual mutual fund information from trusted public "
    "sources for the tracked funds. I cannot recommend buying, selling, "
    "holding, ranking funds, or predicting future returns."
)

REFUSAL_REDIRECT = (
    "You can ask about a fund's risk level, expense ratio, exit load, holdings, "
    "fund manager, benchmark, or lock-in rules."
)


def build_refusal_response(
    *, reason: str, include_redirect: bool = True
) -> Dict[str, object]:
    answer = REFUSAL_MESSAGE
    if include_redirect:
        answer = f"{answer} {REFUSAL_REDIRECT}"
    return {
        "type": "refusal",
        "reason": reason,
        "answer": answer,
        "sources": [],
    }

