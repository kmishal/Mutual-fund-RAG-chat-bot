import assert from "node:assert/strict";
import { mkdtemp, rm, writeFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { createEmbeddingGenerator } from "../src/ingestion/generateEmbeddings.js";
import { indexParsedDocuments } from "../src/ingestion/indexDocuments.js";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const rootDir = path.resolve(__dirname, "..");
const metadataPath = path.join(rootDir, "data", "metadata.sqlite");

test("indexer chunks, embeds, and replaces vectors for parsed documents", async () => {
  const inputDir = await mkdtemp(path.join(os.tmpdir(), "mf-indexing-"));
  const parsedDocument = {
    fundId: "dsp-multicap-fund",
    fundName: "DSP Multicap Fund",
    sourceUrl: "https://groww.in/mutual-funds/dsp-multicap-fund-direct-growth",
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
      topHoldings: "HDFC Bank Ltd; Financial; Equity3.47%",
      schemeDetails: "The scheme seeks long-term capital appreciation.",
    },
    textSections: [
      {
        section: "overview",
        title: "Fund overview",
        text: "About DSP Multicap Fund Direct Growth DSP Multicap Fund is an equity mutual fund scheme. Investment Objective The scheme seeks long-term capital appreciation.",
      },
    ],
  };

  const provider = {
    async embedTexts(texts) {
      return texts.map(() => [1, 2, 3]);
    },
  };
  const embeddingGenerator = await createEmbeddingGenerator({
    config: {
      model: "BAAI/bge-base-en-v1.5",
      dimensions: 3,
      normalize: true,
      queryInstruction: "",
    },
    provider,
  });
  const replacements = [];
  const vectorStore = {
    async replaceFundChunks(fundId, chunks) {
      replacements.push({ fundId, chunks });
      return { upserted: chunks.length };
    },
  };

  try {
    await writeFile(
      path.join(inputDir, "dsp-multicap-fund.json"),
      JSON.stringify(parsedDocument),
      "utf8"
    );

    const summary = await indexParsedDocuments({
      inputDir,
      metadataPath,
      fundId: "dsp-multicap-fund",
      embeddingGenerator,
      vectorStore,
    });

    assert.equal(summary.totalFunds, 1);
    assert.equal(summary.results[0].ok, true);
    assert.equal(replacements.length, 1);
    assert.equal(replacements[0].fundId, "dsp-multicap-fund");
    assert.ok(replacements[0].chunks.length >= 10);
    assert.ok(replacements[0].chunks.every((chunk) => chunk.embedding));
    assert.equal(summary.totalUpserted, replacements[0].chunks.length);
  } finally {
    await rm(inputDir, { recursive: true, force: true });
  }
});
