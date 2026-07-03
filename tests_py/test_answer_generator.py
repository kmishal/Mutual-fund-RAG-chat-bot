from __future__ import annotations

import pytest

from backend.rag.answer_generator import (
    AnswerGenerationConfigurationError,
    GroqAnswerConfig,
    GroqAnswerGenerator,
    build_groq_messages,
    create_groq_answer_config,
)


class MockResponse:
    def __init__(self, status_code: int = 200, payload=None):
        self.status_code = status_code
        self._payload = payload
        self.is_success = 200 <= status_code < 300

    def json(self):
        return self._payload


def test_create_groq_answer_config_requires_api_key():
    with pytest.raises(AnswerGenerationConfigurationError):
        create_groq_answer_config({})

    config = create_groq_answer_config({"GROQ_API_KEY": "test-key"})

    assert config.model == "llama-3.1-8b-instant"
    assert config.max_tokens == 180
    assert config.evidence_char_limit == 700


def test_groq_answer_generator_posts_grounded_chat_payload():
    calls = []

    def fake_fetch(url, *, json, headers):
        calls.append({"url": url, "json": json, "headers": headers})
        return MockResponse(
            payload={
                "choices": [
                    {
                        "message": {
                            "content": "DSP Multicap Fund has an expense ratio of 0.62%."
                        }
                    }
                ]
            }
        )

    generator = GroqAnswerGenerator(
        config=GroqAnswerConfig(api_key="test-key", model="test-model"),
        fetch_impl=fake_fetch,
    )

    answer = generator.generate_answer(
        "What is the expense ratio?",
        fund={"id": "dsp-multicap-fund", "name": "DSP Multicap Fund"},
        evidence=[
            {
                "chunkId": "chunk-1",
                "fieldName": "expenseRatio",
                "text": "Expense ratio: 0.62%",
            }
        ],
    )

    assert answer == "DSP Multicap Fund has an expense ratio of 0.62%."
    assert calls[0]["url"] == "https://api.groq.com/openai/v1/chat/completions"
    assert calls[0]["headers"]["authorization"] == "Bearer test-key"
    assert calls[0]["json"]["model"] == "test-model"
    assert calls[0]["json"]["temperature"] == 0.0
    assert calls[0]["json"]["max_tokens"] == 180
    assert "Expense ratio: 0.62%" in calls[0]["json"]["messages"][1]["content"]


def test_build_groq_messages_instructs_source_grounded_non_advice_answer():
    messages = build_groq_messages(
        "What is the exit load?",
        fund={"id": "dsp-multicap-fund", "name": "DSP Multicap Fund"},
        evidence=[{"chunkId": "chunk-1", "text": "Exit load: 1%"}],
    )

    assert messages[0]["role"] == "system"
    assert "using only the provided evidence" in messages[0]["content"]
    assert "Do not recommend" in messages[0]["content"]
    assert "Exit load: 1%" in messages[1]["content"]


def test_build_groq_messages_truncates_evidence_for_token_budget():
    messages = build_groq_messages(
        "What is the exit load?",
        fund={"id": "dsp-multicap-fund", "name": "DSP Multicap Fund"},
        evidence=[{"chunkId": "chunk-1", "text": "x" * 80}],
        evidence_char_limit=12,
    )

    assert "xxxxxxxxxxxx..." in messages[1]["content"]
    assert "x" * 80 not in messages[1]["content"]
