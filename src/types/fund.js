/**
 * @typedef {Object} Fund
 * @property {string} id
 * @property {string} name
 * @property {string[]} aliases
 * @property {"groww"} sourceType
 * @property {string} sourceUrl
 * @property {"active" | "inactive"} status
 */

export const FUND_STATUSES = Object.freeze({
  ACTIVE: "active",
  INACTIVE: "inactive",
});

export const SOURCE_TYPES = Object.freeze({
  GROWW: "groww",
});

export const FUND_FIELDS = Object.freeze([
  "id",
  "name",
  "aliases",
  "sourceType",
  "sourceUrl",
  "status",
]);
