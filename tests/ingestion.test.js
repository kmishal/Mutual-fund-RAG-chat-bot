import assert from "node:assert/strict";
import { mkdtemp, readFile, rm } from "node:fs/promises";
import { readFileSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import {
  createApprovedSourceSet,
  fetchApprovedSource,
  SourceApprovalError,
} from "../src/ingestion/fetchSources.js";
import { parseGrowwPage } from "../src/ingestion/parseGrowwPage.js";
import { runSourceIngestion } from "../src/ingestion/runIngestion.js";
import { createMetadataStore } from "../src/storage/metadataStore.js";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const rootDir = path.resolve(__dirname, "..");
const metadataPath = path.join(rootDir, "data", "metadata.sqlite");
const fixturePath = path.join(__dirname, "fixtures", "groww-dsp-multicap.html");
const missingFieldsFixturePath = path.join(
  __dirname,
  "fixtures",
  "groww-missing-fields.html"
);

function getDspFund() {
  const store = createMetadataStore(metadataPath);
  try {
    return store.getFundById("dsp-multicap-fund");
  } finally {
    store.close();
  }
}

test("fetcher rejects URLs outside the approved registry", async () => {
  const fund = getDspFund();
  const approvedSourceUrls = createApprovedSourceSet([fund]);

  await assert.rejects(
    () =>
      fetchApprovedSource("https://example.com/not-approved", {
        approvedSourceUrls,
        fetchImpl: async () => {
          throw new Error("fetch should not run for unapproved source");
        },
      }),
    SourceApprovalError
  );
});

test("fetcher returns a failed result instead of throwing on HTTP failures", async () => {
  const fund = getDspFund();
  const approvedSourceUrls = createApprovedSourceSet([fund]);

  const result = await fetchApprovedSource(fund.sourceUrl, {
    approvedSourceUrls,
    retries: 0,
    fetchImpl: async () => ({
      ok: false,
      status: 503,
      text: async () => "",
    }),
  });

  assert.equal(result.ok, false);
  assert.equal(result.status, 503);
  assert.equal(result.html, null);
  assert.match(result.error, /HTTP 503/);
});

test("Groww parser returns normalized parsed document for fixture", () => {
  const fund = getDspFund();
  const html = readFileSync(fixturePath, "utf8");
  const parsed = parseGrowwPage({
    fund,
    html,
    fetchedAt: "2026-07-02T00:00:00.000Z",
  });

  assert.equal(parsed.fundId, "dsp-multicap-fund");
  assert.equal(parsed.fundName, "DSP Multicap Fund");
  assert.equal(parsed.sourceUrl, fund.sourceUrl);
  assert.equal(parsed.fetchedAt, "2026-07-02T00:00:00.000Z");
  assert.equal(parsed.fields.category, "Multi Cap Fund");
  assert.equal(parsed.fields.riskLevel, "Very High Risk");
  assert.equal(parsed.fields.nav, "Rs 14.25");
  assert.equal(parsed.fields.expenseRatio, "0.62%");
  assert.equal(parsed.fields.exitLoad, "1% if redeemed within 12 months");
  assert.equal(parsed.fields.fundManager, "Jane Doe");
  assert.equal(parsed.fields.benchmark, "Nifty 500 Multicap 50:25:25 TRI");
  assert.equal(parsed.fields.taxCategory, "Equity");
  assert.equal(parsed.fields.lockInRules, "No lock-in");
  assert.equal(
    parsed.fields.topHoldings,
    "HDFC Bank, ICICI Bank, Reliance Industries"
  );
  assert.ok(parsed.textSections.length >= 3);
  assert.ok(parsed.textSections.every((section) => section.text.length > 0));
  assert.doesNotMatch(parsed.textSections[0].text, /window.__noise/);
});

test("Groww parser uses null for unavailable fields", () => {
  const fund = getDspFund();
  const html = readFileSync(missingFieldsFixturePath, "utf8");
  const parsed = parseGrowwPage({
    fund,
    html,
    fetchedAt: "2026-07-02T00:00:00.000Z",
  });

  assert.equal(parsed.fields.category, null);
  assert.equal(parsed.fields.expenseRatio, null);
  assert.equal(parsed.fields.exitLoad, null);
  assert.equal(parsed.fields.fundManager, null);
  assert.equal(parsed.textSections[0].section, "overview");
});

test("local ingestion command flow writes parsed output for successful fetches", async () => {
  const outputDir = await mkdtemp(path.join(os.tmpdir(), "mf-ingestion-"));
  const html = readFileSync(fixturePath, "utf8");

  try {
    const results = await runSourceIngestion({
      metadataPath,
      outputDir,
      fundId: "dsp-multicap-fund",
      retries: 0,
      fetchImpl: async () => ({
        ok: true,
        status: 200,
        text: async () => html,
      }),
    });

    assert.equal(results.length, 1);
    assert.equal(results[0].ok, true);

    const parsedJson = JSON.parse(
      await readFile(results[0].outputPath, "utf8")
    );
    assert.equal(parsedJson.fundId, "dsp-multicap-fund");
    assert.equal(parsedJson.fields.expenseRatio, "0.62%");
  } finally {
    await rm(outputDir, { recursive: true, force: true });
  }
});
