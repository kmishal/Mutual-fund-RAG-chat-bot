from __future__ import annotations

from backend.ingestion.chunk_documents import chunk_parsed_document


def create_parsed_document(fund, **overrides):
    parsed = {
        "fundId": fund["id"],
        "fundName": fund["name"],
        "sourceUrl": fund["sourceUrl"],
        "fetchedAt": "2026-07-02T00:00:00.000Z",
        "fields": {
            "category": "Equity Mutual Fund Scheme",
            "riskLevel": "Very High risk",
            "nav": "Rs 14.25",
            "expenseRatio": "0.62%",
            "exitLoad": "1% if redeemed within 12 months",
            "fundManager": "Jane Doe",
            "benchmark": "Nifty 500 Multicap 50:25:25 TRI",
            "taxCategory": "Equity taxation applies",
            "lockInRules": None,
            "topHoldings": "HDFC Bank Ltd; Financial; Equity3.47%ICICI Bank Ltd; Financial; Equity3.34%Reliance Industries Ltd; Energy; Equity2.16%",
            "schemeDetails": "The scheme seeks long-term capital appreciation.",
        },
        "textSections": [
            {
                "section": "overview",
                "title": "Fund overview",
                "text": " ".join(
                    [
                        "StocksInvest in StocksIPOTrack upcoming and ongoing IPOs",
                        "About DSP Multicap Fund Direct Growth DSP Multicap Fund is an equity mutual fund scheme.",
                        "Investment Objective The scheme seeks long-term capital appreciation by investing across market capitalisations.",
                        "Fund benchmark Nifty 500 Multicap 50:25:25 TRI Scheme Information Document",
                        "Fund management Jane Doe is the Current Fund Manager of DSP Multicap Fund.",
                        "Exit load, stamp duty and tax Exit load 1% if redeemed within 12 months. Tax implication Equity taxation applies.",
                        "Minimum investments Minimum SIP amount is Rs 100.",
                    ]
                ),
            }
        ],
    }
    parsed.update(overrides)
    return parsed


def test_chunker_creates_field_first_chunks_with_stable_metadata(dsp_fund):
    chunks = chunk_parsed_document(create_parsed_document(dsp_fund), fund=dsp_fund)
    expense_chunk = next(
        chunk
        for chunk in chunks
        if chunk["chunkId"] == "dsp-multicap-fund_field_expenseRatio"
    )

    assert expense_chunk["chunkType"] == "field"
    assert expense_chunk["fieldName"] == "expenseRatio"
    assert expense_chunk["fundId"] == dsp_fund["id"]
    assert expense_chunk["sourceType"] == "groww"
    assert expense_chunk["status"] == "active"
    assert "Field: Expense Ratio" in expense_chunk["text"]
    assert "Value: 0.62%" in expense_chunk["text"]
    assert len(expense_chunk["textHash"]) == 64


def test_chunker_skips_missing_fields_without_failing(dsp_fund):
    chunks = chunk_parsed_document(create_parsed_document(dsp_fund), fund=dsp_fund)

    assert not any(chunk["fieldName"] == "lockInRules" for chunk in chunks)


def test_top_holdings_are_normalized_into_holdings_chunks(dsp_fund):
    chunks = chunk_parsed_document(create_parsed_document(dsp_fund), fund=dsp_fund)
    holdings_chunk = next(
        chunk
        for chunk in chunks
        if chunk["chunkId"] == "dsp-multicap-fund_field_topHoldings"
    )

    assert holdings_chunk["chunkSubtype"] == "holdings"
    assert "HDFC Bank Ltd; Financial; Equity 3.47%" in holdings_chunk["text"]
    assert "ICICI Bank Ltd; Financial; Equity 3.34%" in holdings_chunk["text"]


def test_overview_chunks_are_cleaned_and_split_by_semantic_anchors(dsp_fund):
    chunks = chunk_parsed_document(create_parsed_document(dsp_fund), fund=dsp_fund)
    section_chunks = [chunk for chunk in chunks if chunk["chunkType"] == "section"]

    assert len(section_chunks) >= 3
    assert any(chunk["sectionName"] == "scheme_details" for chunk in section_chunks)
    assert any(chunk["sectionName"] == "benchmark" for chunk in section_chunks)
    assert not any("StocksInvest" in chunk["text"] for chunk in section_chunks)
    assert all(
        chunk["chunkId"].startswith("dsp-multicap-fund_section_")
        for chunk in section_chunks
    )

