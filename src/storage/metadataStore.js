import { DatabaseSync, constants } from "node:sqlite";

const DEFAULT_METADATA_PATH = "./data/metadata.sqlite";

export function getMetadataPath() {
  return process.env.SQLITE_METADATA_PATH || DEFAULT_METADATA_PATH;
}

export function createMetadataStore(databasePath = getMetadataPath()) {
  const database = new DatabaseSync(databasePath, {
    open: true,
    readOnly: true,
  });

  database.exec(`PRAGMA query_only = ON;`);

  return {
    listFunds() {
      const funds = database
        .prepare(
          `
          SELECT id, name, source_type AS sourceType, source_url AS sourceUrl, status
          FROM funds
          ORDER BY name ASC
          `
        )
        .all();

      const aliasesByFundId = getAliasesByFundId(database);
      return funds.map((fund) => ({
        ...fund,
        aliases: aliasesByFundId.get(fund.id) || [],
      }));
    },

    getFundById(id) {
      const fund = database
        .prepare(
          `
          SELECT id, name, source_type AS sourceType, source_url AS sourceUrl, status
          FROM funds
          WHERE id = ?
          `
        )
        .get(id);

      if (!fund) {
        return null;
      }

      const aliases = database
        .prepare(
          `
          SELECT alias
          FROM fund_aliases
          WHERE fund_id = ?
          ORDER BY alias ASC
          `
        )
        .all(id)
        .map((row) => row.alias);

      return {
        ...fund,
        aliases,
      };
    },

    findFundByAlias(alias) {
      const normalizedAlias = normalizeAlias(alias);
      const match = database
        .prepare(
          `
          SELECT f.id, f.name, f.source_type AS sourceType, f.source_url AS sourceUrl, f.status
          FROM funds f
          LEFT JOIN fund_aliases fa ON fa.fund_id = f.id
          WHERE lower(f.name) = ?
             OR lower(f.id) = ?
             OR lower(fa.alias) = ?
          ORDER BY f.name ASC
          LIMIT 1
          `
        )
        .get(normalizedAlias, normalizedAlias, normalizedAlias);

      return match ? this.getFundById(match.id) : null;
    },

    close() {
      database.close();
    },
  };
}

function getAliasesByFundId(database) {
  const rows = database
    .prepare(
      `
      SELECT fund_id AS fundId, alias
      FROM fund_aliases
      ORDER BY alias ASC
      `
    )
    .all();

  return rows.reduce((aliasesByFundId, row) => {
    const aliases = aliasesByFundId.get(row.fundId) || [];
    aliases.push(row.alias);
    aliasesByFundId.set(row.fundId, aliases);
    return aliasesByFundId;
  }, new Map());
}

function normalizeAlias(value) {
  return String(value || "")
    .trim()
    .toLowerCase();
}

export const SQLITE_OPEN_READONLY = constants.SQLITE_OPEN_READONLY;
