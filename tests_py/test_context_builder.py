from __future__ import annotations

from backend.rag.context_builder import build_context


def result(chunk_id, *, chunk_type, field_name=None, score=0.5, fund_id="dsp-multicap-fund"):
    return {
        "id": chunk_id,
        "chunkId": chunk_id,
        "text": f"text for {chunk_id}",
        "score": score,
        "distance": 1 - score,
        "metadata": {
            "fundId": fund_id,
            "fundName": "DSP Multicap Fund",
            "sourceUrl": "https://groww.in/mutual-funds/dsp-multicap-fund-direct-growth",
            "sourceType": "groww",
            "fetchedAt": "2026-07-02T00:00:00.000Z",
            "chunkType": chunk_type,
            "fieldName": field_name,
        },
    }


def test_context_builder_deduplicates_filters_and_prefers_direct_field_chunks():
    context = build_context(
        [
            result("section-1", chunk_type="section", score=0.99),
            result("nav-field", chunk_type="field", field_name="nav", score=0.4),
            result("nav-field", chunk_type="field", field_name="nav", score=0.4),
            result(
                "other-fund",
                chunk_type="field",
                field_name="nav",
                score=1,
                fund_id="other-fund",
            ),
        ],
        query="What is the NAV?",
        fund_id="dsp-multicap-fund",
        max_items=2,
    )

    assert [item["chunkId"] for item in context["evidence"]] == [
        "nav-field",
        "section-1",
    ]
    assert len(context["sources"]) == 1
    assert context["sources"][0]["fundId"] == "dsp-multicap-fund"


def test_context_builder_bounds_evidence_items():
    context = build_context(
        [
            result("chunk-1", chunk_type="section", score=0.9),
            result("chunk-2", chunk_type="section", score=0.8),
            result("chunk-3", chunk_type="section", score=0.7),
        ],
        query="Tell me about DSP Multicap",
        fund_id="dsp-multicap-fund",
        max_items=2,
    )

    assert [item["chunkId"] for item in context["evidence"]] == [
        "chunk-1",
        "chunk-2",
    ]

