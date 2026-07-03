from __future__ import annotations

from typing import Any, Dict, Optional, Sequence

from backend.config import load_settings
from backend.rag.answer_generator import (
    AnswerGenerationConfigurationError,
    AnswerGenerationError,
    create_groq_answer_generator,
)
from backend.rag.retriever import (
    RETRIEVAL_AVAILABLE,
    RETRIEVAL_CLARIFICATION,
    RETRIEVAL_UNSUPPORTED,
    retrieve_evidence,
)
from backend.safety.input_classifier import classify_input
from backend.safety.output_validator import (
    REASON_MISSING_SOURCE_GROUNDING,
    validate_output,
)

CHAT_ANSWER = "answer"
CHAT_CLARIFICATION = "clarification"
CHAT_UNSUPPORTED = "unsupported"
CHAT_UNAVAILABLE = "unavailable"

UNSUPPORTED_ANSWER = (
    "I can only answer factual questions about the tracked funds in the source "
    "registry. I could not match this request to a tracked fund."
)

CLARIFICATION_ANSWER = (
    "I found more than one tracked fund that could match this question. Please "
    "choose one tracked fund to continue."
)

UNAVAILABLE_ANSWER = (
    "I could not find enough source evidence to answer that question for the "
    "tracked fund."
)


def handle_chat(
    message: str,
    *,
    selected_fund_id: Optional[str] = None,
    funds: Optional[Sequence[Dict[str, Any]]] = None,
    metadata_path: Optional[str] = None,
    retriever: Optional[Any] = None,
    answer_generator: Optional[Any] = None,
) -> Dict[str, Any]:
    settings = load_settings()
    safety = classify_input(message)
    if not safety["allowed"]:
        return safety["refusal"]

    try:
        retrieval = run_retrieval(
            message,
            selected_fund_id=selected_fund_id,
            funds=funds,
            metadata_path=metadata_path,
            retriever=retriever,
            top_k=settings.groq_context_max_items,
            max_context_items=settings.groq_context_max_items,
        )
    except Exception:
        return build_unavailable_response(
            {"fund": None},
            reason="retrieval_unavailable",
        )

    if retrieval["status"] == RETRIEVAL_CLARIFICATION:
        return build_clarification_response(retrieval)

    if retrieval["status"] == RETRIEVAL_UNSUPPORTED:
        return build_unsupported_response(retrieval)

    if retrieval["status"] != RETRIEVAL_AVAILABLE:
        return build_unavailable_response(retrieval)

    generated = generate_answer(
        message,
        retrieval=retrieval,
        answer_generator=answer_generator,
    )
    if generated["type"] != CHAT_ANSWER:
        return generated
    if answer_reports_insufficient_evidence(generated["answer"]):
        return build_unavailable_response(
            retrieval,
            reason="generated_insufficient_evidence",
        )

    validation = validate_output(
        generated["answer"],
        sources=retrieval["sources"],
        evidence=retrieval["evidence"],
        response_type=CHAT_ANSWER,
        require_sources=True,
    )
    if not validation["safe"]:
        if validation["reasons"] == [REASON_MISSING_SOURCE_GROUNDING]:
            return build_unavailable_response(
                retrieval,
                reason=REASON_MISSING_SOURCE_GROUNDING,
            )
        return validation["refusal"]

    return {
        "type": CHAT_ANSWER,
        "answer": generated["answer"],
        "sources": retrieval["sources"],
        "confidence": "source-grounded",
        "fundId": retrieval["fund"]["id"],
        "fundName": retrieval["fund"]["name"],
    }


def run_retrieval(
    message: str,
    *,
    selected_fund_id: Optional[str],
    funds: Optional[Sequence[Dict[str, Any]]],
    metadata_path: Optional[str],
    retriever: Optional[Any],
    top_k: int,
    max_context_items: int,
) -> Dict[str, Any]:
    active_retriever = retriever or retrieve_evidence
    kwargs: Dict[str, Any] = {
        "selected_fund_id": selected_fund_id,
        "top_k": top_k,
        "max_context_items": max_context_items,
    }
    if funds is not None:
        kwargs["funds"] = funds
    elif metadata_path is not None:
        kwargs["metadata_path"] = metadata_path
    return active_retriever(message, **kwargs)


def generate_answer(
    message: str,
    *,
    retrieval: Dict[str, Any],
    answer_generator: Optional[Any],
) -> Dict[str, Any]:
    try:
        generator = answer_generator or create_groq_answer_generator()
        answer = generator.generate_answer(
            message,
            fund=retrieval["fund"],
            evidence=retrieval["evidence"],
        )
    except (AnswerGenerationConfigurationError, AnswerGenerationError):
        return build_unavailable_response(
            retrieval,
            reason="answer_generation_unavailable",
        )

    return {"type": CHAT_ANSWER, "answer": answer}


def answer_reports_insufficient_evidence(answer: str) -> bool:
    normalized = " ".join(str(answer or "").lower().split())
    indicators = [
        "insufficient evidence",
        "not enough evidence",
        "not available in the provided evidence",
        "does not include information",
        "does not include the information",
        "does not specify",
        "cannot determine",
        "could not determine",
    ]
    return any(indicator in normalized for indicator in indicators)


def build_clarification_response(retrieval: Dict[str, Any]) -> Dict[str, Any]:
    resolution = retrieval.get("resolution") or {}
    return {
        "type": CHAT_CLARIFICATION,
        "answer": CLARIFICATION_ANSWER,
        "sources": [],
        "reason": resolution.get("reason"),
        "options": resolution.get("options") or [],
    }


def build_unsupported_response(retrieval: Dict[str, Any]) -> Dict[str, Any]:
    resolution = retrieval.get("resolution") or {}
    return {
        "type": CHAT_UNSUPPORTED,
        "answer": UNSUPPORTED_ANSWER,
        "sources": [],
        "reason": resolution.get("reason"),
    }


def build_unavailable_response(
    retrieval: Dict[str, Any], *, reason: str = "missing_evidence"
) -> Dict[str, Any]:
    fund = retrieval.get("fund") or {}
    response = {
        "type": CHAT_UNAVAILABLE,
        "answer": UNAVAILABLE_ANSWER,
        "sources": [],
        "reason": reason,
    }
    if fund:
        response["fundId"] = fund.get("id")
        response["fundName"] = fund.get("name")
    return response
