import assert from "node:assert/strict";
import test from "node:test";
import { chunkParsedDocument } from "../src/ingestion/chunkDocuments.js";

const fund = Object.freeze({
  id: "dsp-multicap-fund",
  name: "DSP Multicap Fund",
  sourceType: "groww",
  sourceUrl: "https://groww.in/mutual-funds/dsp-multicap-fund-direct-growth",
  status: "active",
});

function createParsedDocument(overrides = {}) {
  return {
    fundId: fund.id,
    fundName: fund.name,
    sourceUrl: fund.sourceUrl,
    fetchedAt: "2026-07-02T00:00:00.000Z",
    fields: {
      category: "Equity Mutual Fund Scheme",
      riskLevel: "Very High risk",
      nav: "Rs 14.25",
      expenseRatio: "0.62%",
      exitLoad: "1% if redeemed within 12 months",
      fundManager: "Jane Doe",
      benchmark: "Nifty 500 Multicap 50:25:25 TRI",
      taxCategory: "Equity taxation applies",
      lockInRules: null,
      topHoldings:
        "HDFC Bank Ltd; Financial; Equity3.47%ICICI Bank Ltd; Financial; Equity3.34%Reliance Industries Ltd; Energy; Equity2.16%",
      schemeDetails: "The scheme seeks long-term capital appreciation.",
    },
    textSections: [
      {
        section: "overview",
        title: "Fund overview",
        text: [
          "StocksInvest in StocksIPOTrack upcoming and ongoing IPOs",
          "About DSP Multicap Fund Direct Growth DSP Multicap Fund is an equity mutual fund scheme.",
          "Investment Objective The scheme seeks long-term capital appreciation by investing across market capitalisations.",
          "Fund benchmark Nifty 500 Multicap 50:25:25 TRI Scheme Information Document",
          "Fund management Jane Doe is the Current Fund Manager of DSP Multicap Fund.",
          "Exit load, stamp duty and tax Exit load 1% if redeemed within 12 months. Tax implication Equity taxation applies.",
          "Minimum investments Minimum SIP amount is Rs 100.",
        ].join(" "),
      },
    ],
    ...overrides,
  };
}

test("chunker creates field-first chunks with stable metadata", () => {
  const chunks = chunkParsedDocument(createParsedDocument(), { fund });
  const expenseChunk = chunks.find(
    (chunk) => chunk.chunkId === "dsp-multicap-fund_field_expenseRatio"
  );

  assert.ok(expenseChunk);
  assert.equal(expenseChunk.chunkType, "field");
  assert.equal(expenseChunk.fieldName, "expenseRatio");
  assert.equal(expenseChunk.fundId, fund.id);
  assert.equal(expenseChunk.sourceType, "groww");
  assert.equal(expenseChunk.status, "active");
  assert.match(expenseChunk.text, /Field: Expense Ratio/);
  assert.match(expenseChunk.text, /Value: 0\.62%/);
  assert.match(expenseChunk.textHash, /^[a-f0-9]{64}$/);
});

test("chunker skips missing fields without failing", () => {
  const chunks = chunkParsedDocument(createParsedDocument(), { fund });

  assert.equal(
    chunks.some((chunk) => chunk.fieldName === "lockInRules"),
    false
  );
});

test("top holdings are normalized into holdings chunks", () => {
  const chunks = chunkParsedDocument(createParsedDocument(), { fund });
  const holdingsChunk = chunks.find(
    (chunk) => chunk.chunkId === "dsp-multicap-fund_field_topHoldings"
  );

  assert.ok(holdingsChunk);
  assert.equal(holdingsChunk.chunkSubtype, "holdings");
  assert.match(holdingsChunk.text, /HDFC Bank Ltd; Financial; Equity 3\.47%/);
  assert.match(holdingsChunk.text, /ICICI Bank Ltd; Financial; Equity 3\.34%/);
});

test("overview chunks are cleaned and split by semantic anchors", () => {
  const chunks = chunkParsedDocument(createParsedDocument(), { fund });
  const sectionChunks = chunks.filter((chunk) => chunk.chunkType === "section");

  assert.ok(sectionChunks.length >= 3);
  assert.equal(
    sectionChunks.some((chunk) => chunk.sectionName === "scheme_details"),
    true
  );
  assert.equal(
    sectionChunks.some((chunk) => chunk.sectionName === "benchmark"),
    true
  );
  assert.equal(
    sectionChunks.some((chunk) => /StocksInvest/.test(chunk.text)),
    false
  );
  assert.ok(
    sectionChunks.every((chunk) =>
      chunk.chunkId.startsWith("dsp-multicap-fund_section_")
    )
  );
});
