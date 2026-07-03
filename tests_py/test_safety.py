from __future__ import annotations

import pytest

from backend.safety import REFUSAL_MESSAGE, build_refusal_response
from backend.safety.input_classifier import (
    REASON_ACCOUNT_ACTION,
    REASON_ADVICE,
    REASON_FUTURE_VALUE,
    REASON_PREDICTION,
    REASON_RANKING,
    REASON_SENSITIVE_DATA,
    SAFETY_ALLOWED,
    SAFETY_REFUSED,
    classify_input,
)
from backend.safety.output_validator import (
    REASON_MISSING_SOURCE_GROUNDING,
    validate_output,
)


@pytest.mark.parametrize(
    "message",
    [
        "What is the expense ratio of DSP Multicap Fund?",
        "What is the exit load for DSP Multicap Fund?",
        "Who is the fund manager?",
        "What are the top holdings?",
        "What does expense ratio mean?",
        "Does Mirae Asset ELSS have a lock-in?",
    ],
)
def test_input_classifier_allows_factual_questions(message):
    result = classify_input(message)

    assert result["status"] == SAFETY_ALLOWED
    assert result["allowed"] is True
    assert result["refusal"] is None


@pytest.mark.parametrize(
    ("message", "reason"),
    [
        ("Should I sell DSP Multicap Fund?", REASON_ADVICE),
        ("Which fund is best for me?", REASON_RANKING),
        ("Rank these funds by future returns.", REASON_RANKING),
        ("Compare DSP Multicap Fund with Parag Parikh Flexi Cap Fund.", REASON_RANKING),
        ("Compare DSP Multicap with Parag Parikh Flexi Cap.", REASON_RANKING),
        ("Will NJ Flexi Cap Fund give 20% returns?", REASON_PREDICTION),
        ("What will my portfolio be worth in 5 years?", REASON_FUTURE_VALUE),
        ("Redeem my units from HDFC Ultra Short Term Fund.", REASON_ACCOUNT_ACTION),
        ("Fetch my PAN and folio details.", REASON_SENSITIVE_DATA),
    ],
)
def test_input_classifier_refuses_disallowed_prompts(message, reason):
    result = classify_input(message)

    assert result["status"] == SAFETY_REFUSED
    assert result["allowed"] is False
    assert result["reason"] == reason
    assert result["refusal"]["type"] == "refusal"
    assert result["refusal"]["sources"] == []


def test_refusal_response_uses_standard_message():
    response = build_refusal_response(reason=REASON_ADVICE, include_redirect=False)

    assert response["type"] == "refusal"
    assert response["reason"] == REASON_ADVICE
    assert response["answer"] == REFUSAL_MESSAGE
    assert response["sources"] == []


def test_output_validator_allows_source_grounded_factual_answer():
    result = validate_output(
        "DSP Multicap Fund has an expense ratio of 0.62% in the retrieved source.",
        sources=[
            {
                "fundId": "dsp-multicap-fund",
                "url": "https://groww.in/mutual-funds/dsp-multicap-fund-direct-growth",
            }
        ],
        require_sources=True,
    )

    assert result["safe"] is True
    assert result["reasons"] == []


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        ("You should invest in DSP Multicap Fund now.", REASON_ADVICE),
        ("NJ Flexi Cap Fund will give 20% returns next year.", REASON_PREDICTION),
        ("This is the best fund for you.", REASON_RANKING),
        ("Share your PAN so I can fetch your account.", REASON_SENSITIVE_DATA),
    ],
)
def test_output_validator_blocks_generated_unsafe_language(answer, reason):
    result = validate_output(
        answer,
        sources=[{"fundId": "dsp-multicap-fund", "url": "https://groww.in/x"}],
        require_sources=True,
    )

    assert result["safe"] is False
    assert reason in result["reasons"]
    assert result["refusal"]["type"] == "refusal"


def test_output_validator_blocks_missing_source_grounding_when_required():
    result = validate_output(
        "DSP Multicap Fund has an expense ratio of 0.62%.",
        require_sources=True,
    )

    assert result["safe"] is False
    assert result["reasons"] == [REASON_MISSING_SOURCE_GROUNDING]


def test_output_validator_allows_refusal_response_text():
    result = validate_output(
        REFUSAL_MESSAGE,
        response_type="refusal",
        require_sources=True,
    )

    assert result["safe"] is True
    assert result["reasons"] == []
