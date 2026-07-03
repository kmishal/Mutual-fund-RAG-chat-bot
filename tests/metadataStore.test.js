import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { DatabaseSync } from "node:sqlite";
import { fileURLToPath } from "node:url";
import path from "node:path";
import {
  FundRegistryValidationError,
  validateFundRegistry,
} from "../src/storage/fundRegistryValidation.js";
import { createMetadataStore } from "../src/storage/metadataStore.js";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const rootDir = path.resolve(__dirname, "..");
const seedPath = path.join(rootDir, "config", "funds.seed.json");
const metadataPath = path.join(rootDir, "data", "metadata.sqlite");

function loadSeedFunds() {
  return JSON.parse(readFileSync(seedPath, "utf8"));
}

test("seed registry validates all tracked funds", () => {
  const funds = validateFundRegistry(loadSeedFunds());

  assert.equal(funds.length, 12);
  for (const fund of funds) {
    assert.ok(fund.id);
    assert.ok(fund.name);
    assert.ok(Array.isArray(fund.aliases));
    assert.equal(fund.sourceType, "groww");
    assert.match(fund.sourceUrl, /^https:\/\/groww\.in\/mutual-funds\//);
    assert.equal(fund.status, "active");
  }
});

test("registry validation rejects duplicate fund ids", () => {
  const funds = loadSeedFunds();
  funds[1] = {
    ...funds[1],
    id: funds[0].id,
  };

  assert.throws(() => validateFundRegistry(funds), FundRegistryValidationError);
});

test("registry validation rejects duplicate source urls", () => {
  const funds = loadSeedFunds();
  funds[1] = {
    ...funds[1],
    sourceUrl: funds[0].sourceUrl,
  };

  assert.throws(() => validateFundRegistry(funds), FundRegistryValidationError);
});

test("registry validation rejects non-Groww mutual fund urls", () => {
  const funds = loadSeedFunds();
  funds[0] = {
    ...funds[0],
    sourceUrl: "https://example.com/not-approved",
  };

  assert.throws(() => validateFundRegistry(funds), FundRegistryValidationError);
});

test("read-only SQLite metadata store lists all funds", () => {
  const store = createMetadataStore(metadataPath);

  try {
    const funds = store.listFunds();
    assert.equal(funds.length, 12);
    assert.ok(funds.every((fund) => fund.sourceType === "groww"));
    assert.ok(funds.every((fund) => fund.status === "active"));
  } finally {
    store.close();
  }
});

test("metadata store can resolve by id and alias", () => {
  const store = createMetadataStore(metadataPath);

  try {
    const byId = store.getFundById("dsp-multicap-fund");
    assert.equal(byId.name, "DSP Multicap Fund");

    const byAlias = store.findFundByAlias("Mirae ELSS");
    assert.equal(byAlias.id, "mirae-asset-elss-tax-saver-fund");
  } finally {
    store.close();
  }
});

test("metadata SQLite file can be opened in read-only query mode", () => {
  const database = new DatabaseSync(metadataPath, {
    open: true,
    readOnly: true,
  });

  try {
    database.exec("PRAGMA query_only = ON;");
    const count = database.prepare("SELECT COUNT(*) AS count FROM funds").get();
    assert.equal(count.count, 12);
    assert.throws(() => {
      database.exec(`
        INSERT INTO funds (id, name, source_type, source_url, status)
        VALUES ('bad', 'Bad', 'groww', 'https://groww.in/mutual-funds/bad', 'active')
      `);
    });
  } finally {
    database.close();
  }
});
