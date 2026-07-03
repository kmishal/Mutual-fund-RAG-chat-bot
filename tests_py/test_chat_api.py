from __future__ import annotations

from fastapi.testclient import TestClient

from backend.api.app import create_app


class FakeRetriever:
    def __init__(self, result):
        self.result = result
        self.calls = []

    def __call__(self, query, **kwargs):
        self.calls.append({"query": query, "kwargs": kwargs})
        return self.result


class FakeAnswerGenerator:
    def __init__(self, answer):
        self.answer = answer
        self.calls = []

    def generate_answer(self, message, *, fund, evidence):
        self.calls.append(
            {
                "message": message,
                "fund": fund,
                "evidence": evidence,
            }
        )
        return self.answer


def available_retrieval():
    return {
        "status": "available",
        "resolution": {
            "status": "resolved",
            "reason": "exact_or_alias",
            "fundId": "dsp-multicap-fund",
        },
        "fund": {
            "id": "dsp-multicap-fund",
            "name": "DSP Multicap Fund",
            "aliases": ["DSP Multicap"],
            "sourceType": "groww",
            "sourceUrl": "https://groww.in/mutual-funds/dsp-multicap-fund-direct-growth",
            "status": "active",
        },
        "evidence": [
            {
                "chunkId": "dsp-multicap-fund_field_expenseRatio",
                "text": "Fund: DSP Multicap Fund\nField: Expense ratio\nValue: 0.62%",
                "fundId": "dsp-multicap-fund",
                "fundName": "DSP Multicap Fund",
                "sourceUrl": "https://groww.in/mutual-funds/dsp-multicap-fund-direct-growth",
                "sourceType": "groww",
                "fetchedAt": "2026-07-02T00:00:00+05:30",
                "chunkType": "field",
                "fieldName": "expenseRatio",
            }
        ],
        "sources": [
            {
                "fundId": "dsp-multicap-fund",
                "fundName": "DSP Multicap Fund",
                "url": "https://groww.in/mutual-funds/dsp-multicap-fund-direct-growth",
                "sourceType": "groww",
                "fetchedAt": "2026-07-02T00:00:00+05:30",
            }
        ],
    }


def test_chat_endpoint_returns_source_grounded_answer(root_dir):
    retriever = FakeRetriever(available_retrieval())
    generator = FakeAnswerGenerator(
        "DSP Multicap Fund has an expense ratio of 0.62% in the retrieved source."
    )
    app = create_app(
        metadata_path=str(root_dir / "data" / "metadata.sqlite"),
        chat_retriever=retriever,
        answer_generator=generator,
    )
    client = TestClient(app)

    response = client.post(
        "/chat",
        json={"message": "What is the expense ratio of DSP Multicap Fund?"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["type"] == "answer"
    assert payload["confidence"] == "source-grounded"
    assert payload["fundId"] == "dsp-multicap-fund"
    assert payload["sources"][0]["url"].startswith("https://groww.in/")
    assert retriever.calls[0]["kwargs"]["selected_fund_id"] is None
    assert retriever.calls[0]["kwargs"]["top_k"] == 3
    assert retriever.calls[0]["kwargs"]["max_context_items"] == 3
    assert generator.calls[0]["fund"]["id"] == "dsp-multicap-fund"


def test_chat_endpoint_passes_selected_fund_id_to_retriever(root_dir):
    retriever = FakeRetriever(available_retrieval())
    generator = FakeAnswerGenerator("The NAV is present in the retrieved source.")
    app = create_app(
        metadata_path=str(root_dir / "data" / "metadata.sqlite"),
        chat_retriever=retriever,
        answer_generator=generator,
    )
    client = TestClient(app)

    response = client.post(
        "/chat",
        json={
            "message": "What is the NAV?",
            "selectedFundId": "dsp-multicap-fund",
        },
    )

    assert response.status_code == 200
    assert retriever.calls[0]["kwargs"]["selected_fund_id"] == "dsp-multicap-fund"


def test_chat_endpoint_refuses_advice_before_retrieval(root_dir):
    retriever = FakeRetriever(available_retrieval())
    generator = FakeAnswerGenerator("unused")
    app = create_app(
        metadata_path=str(root_dir / "data" / "metadata.sqlite"),
        chat_retriever=retriever,
        answer_generator=generator,
    )
    client = TestClient(app)

    response = client.post(
        "/chat",
        json={"message": "Should I buy DSP Multicap Fund?"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["type"] == "refusal"
    assert payload["sources"] == []
    assert retriever.calls == []
    assert generator.calls == []


def test_chat_endpoint_returns_clarification_without_generation(root_dir):
    retriever = FakeRetriever(
        {
            "status": "clarification",
            "resolution": {
                "reason": "ambiguous_partial",
                "options": [
                    {
                        "id": "edelweiss-small-cap-fund",
                        "name": "Edelweiss Small Cap Fund",
                        "aliases": ["Edelweiss Small Cap"],
                    },
                    {
                        "id": "mahindra-manulife-small-cap-fund",
                        "name": "Mahindra Manulife Small Cap Fund",
                        "aliases": ["Mahindra Small Cap"],
                    },
                ],
            },
            "fund": None,
            "evidence": [],
            "sources": [],
        }
    )
    generator = FakeAnswerGenerator("unused")
    app = create_app(
        metadata_path=str(root_dir / "data" / "metadata.sqlite"),
        chat_retriever=retriever,
        answer_generator=generator,
    )
    client = TestClient(app)

    response = client.post(
        "/chat",
        json={"message": "What is the risk level of the small cap fund?"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["type"] == "clarification"
    assert payload["reason"] == "ambiguous_partial"
    assert {option["id"] for option in payload["options"]} == {
        "edelweiss-small-cap-fund",
        "mahindra-manulife-small-cap-fund",
    }
    assert generator.calls == []


def test_chat_endpoint_returns_unsupported_without_generation(root_dir):
    retriever = FakeRetriever(
        {
            "status": "unsupported",
            "resolution": {"reason": "no_tracked_fund_match", "options": []},
            "fund": None,
            "evidence": [],
            "sources": [],
        }
    )
    generator = FakeAnswerGenerator("unused")
    app = create_app(
        metadata_path=str(root_dir / "data" / "metadata.sqlite"),
        chat_retriever=retriever,
        answer_generator=generator,
    )
    client = TestClient(app)

    response = client.post(
        "/chat",
        json={"message": "What is the expense ratio of Axis Bluechip Fund?"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["type"] == "unsupported"
    assert payload["sources"] == []
    assert payload["reason"] == "no_tracked_fund_match"
    assert generator.calls == []


def test_chat_endpoint_returns_unavailable_for_missing_evidence(root_dir):
    retriever = FakeRetriever(
        {
            "status": "unavailable",
            "resolution": {"reason": "exact_or_alias"},
            "fund": {
                "id": "dsp-multicap-fund",
                "name": "DSP Multicap Fund",
            },
            "evidence": [],
            "sources": [],
        }
    )
    generator = FakeAnswerGenerator("unused")
    app = create_app(
        metadata_path=str(root_dir / "data" / "metadata.sqlite"),
        chat_retriever=retriever,
        answer_generator=generator,
    )
    client = TestClient(app)

    response = client.post(
        "/chat",
        json={
            "message": "What is the exact portfolio turnover ratio of DSP Multicap?"
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["type"] == "unavailable"
    assert payload["fundId"] == "dsp-multicap-fund"
    assert payload["sources"] == []
    assert generator.calls == []


def test_chat_endpoint_returns_unavailable_when_retrieval_fails(root_dir):
    def failing_retriever(_query, **_kwargs):
        raise RuntimeError("Chroma is offline")

    generator = FakeAnswerGenerator("unused")
    app = create_app(
        metadata_path=str(root_dir / "data" / "metadata.sqlite"),
        chat_retriever=failing_retriever,
        answer_generator=generator,
    )
    client = TestClient(app)

    response = client.post(
        "/chat",
        json={"message": "What is the expense ratio of DSP Multicap Fund?"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["type"] == "unavailable"
    assert payload["reason"] == "retrieval_unavailable"
    assert payload["sources"] == []
    assert generator.calls == []


def test_chat_endpoint_blocks_unsafe_generated_answer(root_dir):
    retriever = FakeRetriever(available_retrieval())
    generator = FakeAnswerGenerator("You should invest in DSP Multicap Fund now.")
    app = create_app(
        metadata_path=str(root_dir / "data" / "metadata.sqlite"),
        chat_retriever=retriever,
        answer_generator=generator,
    )
    client = TestClient(app)

    response = client.post(
        "/chat",
        json={"message": "What is the expense ratio of DSP Multicap Fund?"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["type"] == "refusal"
    assert payload["sources"] == []
    assert generator.calls


def test_chat_endpoint_returns_unavailable_when_model_reports_missing_evidence(root_dir):
    retriever = FakeRetriever(available_retrieval())
    generator = FakeAnswerGenerator(
        "There is insufficient evidence to determine the exact portfolio turnover ratio."
    )
    app = create_app(
        metadata_path=str(root_dir / "data" / "metadata.sqlite"),
        chat_retriever=retriever,
        answer_generator=generator,
    )
    client = TestClient(app)

    response = client.post(
        "/chat",
        json={"message": "What is the exact portfolio turnover ratio of DSP Multicap?"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["type"] == "unavailable"
    assert payload["reason"] == "generated_insufficient_evidence"
    assert payload["sources"] == []


def test_chat_endpoint_rejects_blank_message(root_dir):
    app = create_app(metadata_path=str(root_dir / "data" / "metadata.sqlite"))
    client = TestClient(app)

    response = client.post("/chat", json={"message": "   "})

    assert response.status_code == 422
