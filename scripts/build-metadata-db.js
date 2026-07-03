import { DatabaseSync } from "node:sqlite";
import { mkdirSync, readFileSync, rmSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { validateFundRegistry } from "../src/storage/fundRegistryValidation.js";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const rootDir = path.resolve(__dirname, "..");
const seedPath = path.join(rootDir, "config", "funds.seed.json");
const databasePath = path.join(rootDir, "data", "metadata.sqlite");

const funds = validateFundRegistry(JSON.parse(readFileSync(seedPath, "utf8")));

mkdirSync(path.dirname(databasePath), { recursive: true });
rmSync(databasePath, { force: true });

const database = new DatabaseSync(databasePath);

database.exec(`
  PRAGMA foreign_keys = ON;

  CREATE TABLE funds (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    source_type TEXT NOT NULL,
    source_url TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
  );

  CREATE TABLE fund_aliases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fund_id TEXT NOT NULL,
    alias TEXT NOT NULL,
    UNIQUE (fund_id, alias),
    FOREIGN KEY (fund_id) REFERENCES funds(id) ON DELETE CASCADE
  );
`);

const insertFund = database.prepare(`
  INSERT INTO funds (id, name, source_type, source_url, status)
  VALUES (?, ?, ?, ?, ?)
`);

const insertAlias = database.prepare(`
  INSERT INTO fund_aliases (fund_id, alias)
  VALUES (?, ?)
`);

database.exec("BEGIN TRANSACTION");

try {
  for (const fund of funds) {
    insertFund.run(
      fund.id,
      fund.name,
      fund.sourceType,
      fund.sourceUrl,
      fund.status
    );

    for (const alias of fund.aliases) {
      insertAlias.run(fund.id, alias);
    }
  }

  database.exec("COMMIT");
} catch (error) {
  database.exec("ROLLBACK");
  throw error;
} finally {
  database.close();
}

console.log(
  `Created ${path.relative(rootDir, databasePath)} with ${funds.length} funds.`
);
