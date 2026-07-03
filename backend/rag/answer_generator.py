from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Mapping, Optional, Sequence

import httpx

from backend.config import DEFAULT_GROQ_MAX_TOKENS, load_settings

DEFAULT_GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"


class AnswerGenerationConfigurationError(ValueError):
    pass


class AnswerGenerationError(RuntimeError):
    pass


@dataclass(frozen=True)
class GroqAnswerConfig:
    api_key: str
    model: str
    endpoint: str = DEFAULT_GROQ_CHAT_URL
    temperature: float = 0.0
    max_tokens: int = DEFAULT_GROQ_MAX_TOKENS
    evidence_char_limit: int = 700


def create_groq_answer_config(
    env: Optional[Mapping[str, str]] = None,
) -> GroqAnswerConfig:
    settings = load_settings(env)
    if not settings.groq_api_key:
        raise AnswerGenerationConfigurationError("GROQ_API_KEY is required")
    if not settings.groq_chat_model:
        raise AnswerGenerationConfigurationError("GROQ_CHAT_MODEL is required")
    return GroqAnswerConfig(
        api_key=settings.groq_api_key,
        model=settings.groq_chat_model,
        max_tokens=settings.groq_max_tokens,
        evidence_char_limit=settings.groq_evidence_char_limit,
    )


class GroqAnswerGenerator:
    def __init__(
        self,
        *,
        config: GroqAnswerConfig,
        fetch_impl: Optional[Any] = None,
    ):
        self.config = config
        self.fetch_impl = fetch_impl

    def generate_answer(
        self,
        message: str,
        *,
        fund: Dict[str, Any],
        evidence: Sequence[Dict[str, Any]],
    ) -> str:
        payload = {
            "model": self.config.model,
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens,
            "messages": build_groq_messages(
                message,
                fund=fund,
                evidence=evidence,
                evidence_char_limit=self.config.evidence_char_limit,
            ),
        }
        headers = {
            "authorization": f"Bearer {self.config.api_key}",
            "content-type": "application/json",
        }

        if self.fetch_impl is not None:
            response = self.fetch_impl(
                self.config.endpoint,
                json=payload,
                headers=headers,
            )
        else:
            response = httpx.post(
                self.config.endpoint,
                json=payload,
                headers=headers,
                timeout=60,
            )

        if not response_is_success(response):
            raise AnswerGenerationError(
                f"Groq answer generation failed with HTTP {get_response_status(response)}"
            )

        answer = extract_chat_answer(response_json(response))
        if not answer:
            raise AnswerGenerationError("Groq answer generation returned an empty answer")
        return answer


def create_groq_answer_generator(
    *,
    config: Optional[GroqAnswerConfig] = None,
    fetch_impl: Optional[Any] = None,
    env: Optional[Mapping[str, str]] = None,
) -> GroqAnswerGenerator:
    return GroqAnswerGenerator(
        config=config or create_groq_answer_config(env),
        fetch_impl=fetch_impl,
    )


def build_groq_messages(
    message: str,
    *,
    fund: Dict[str, Any],
    evidence: Sequence[Dict[str, Any]],
    evidence_char_limit: int = 700,
) -> Sequence[Dict[str, str]]:
    return [
        {
            "role": "system",
            "content": (
                "Answer factual questions about one tracked mutual fund using only "
                "the provided evidence. If evidence is insufficient, say so. Do not "
                "recommend, rank, advise transactions, or predict returns. Keep the "
                "answer under 120 words."
            ),
        },
        {
            "role": "user",
            "content": build_grounded_user_prompt(
                message,
                fund=fund,
                evidence=evidence,
                evidence_char_limit=evidence_char_limit,
            ),
        },
    ]


def build_grounded_user_prompt(
    message: str,
    *,
    fund: Dict[str, Any],
    evidence: Sequence[Dict[str, Any]],
    evidence_char_limit: int = 700,
) -> str:
    evidence_text = "\n\n".join(
        format_evidence_item(index + 1, item, char_limit=evidence_char_limit)
        for index, item in enumerate(evidence)
    )
    return (
        f"Question: {message}\n"
        f"Fund: {fund.get('name')} ({fund.get('id')})\n\n"
        f"Evidence:\n{evidence_text}\n\n"
        "Answer only from the evidence."
    )


def format_evidence_item(
    index: int, item: Dict[str, Any], *, char_limit: int = 700
) -> str:
    labels = [
        f"E{index}",
        f"fieldName={item.get('fieldName')}",
        f"sectionName={item.get('sectionName')}",
    ]
    metadata = " | ".join(label for label in labels if not label.endswith("=None"))
    return f"{metadata}\n{truncate_text(item.get('text') or '', char_limit)}"


def truncate_text(value: str, char_limit: int) -> str:
    text = " ".join(str(value or "").split())
    if char_limit <= 0 or len(text) <= char_limit:
        return text
    return f"{text[:char_limit].rstrip()}..."


def extract_chat_answer(payload: Any) -> str:
    choices = payload.get("choices") if isinstance(payload, dict) else None
    if not choices:
        return ""
    message = choices[0].get("message") if isinstance(choices[0], dict) else None
    if not isinstance(message, dict):
        return ""
    return str(message.get("content") or "").strip()


def response_is_success(response: Any) -> bool:
    if hasattr(response, "is_success"):
        return bool(response.is_success)
    status = get_response_status(response)
    return 200 <= status < 300


def get_response_status(response: Any) -> int:
    return int(getattr(response, "status_code", getattr(response, "status", 0)))


def response_json(response: Any) -> Any:
    value = getattr(response, "json")
    return value() if callable(value) else value
