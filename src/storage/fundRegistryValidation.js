import { FUND_STATUSES, SOURCE_TYPES } from "../types/fund.js";

const GROWW_MUTUAL_FUND_ORIGIN = "https://groww.in";
const GROWW_MUTUAL_FUND_PATH_PREFIX = "/mutual-funds/";

export class FundRegistryValidationError extends Error {
  constructor(errors) {
    super(errors.join("; "));
    this.name = "FundRegistryValidationError";
    this.errors = errors;
  }
}

export function validateFundRegistry(funds) {
  const errors = [];
  const ids = new Set();
  const sourceUrls = new Set();

  if (!Array.isArray(funds)) {
    throw new FundRegistryValidationError(["Fund registry must be an array."]);
  }

  funds.forEach((fund, index) => {
    const label = fund?.id ?? `fund at index ${index}`;

    if (!fund || typeof fund !== "object") {
      errors.push(`Invalid fund record at index ${index}.`);
      return;
    }

    if (!isNonEmptyString(fund.id)) {
      errors.push(`${label}: id is required.`);
    } else if (ids.has(fund.id)) {
      errors.push(`${label}: duplicate fund id.`);
    } else {
      ids.add(fund.id);
    }

    if (!isNonEmptyString(fund.name)) {
      errors.push(`${label}: name is required.`);
    }

    if (!Array.isArray(fund.aliases)) {
      errors.push(`${label}: aliases must be an array.`);
    } else if (!fund.aliases.every(isNonEmptyString)) {
      errors.push(`${label}: aliases must contain only non-empty strings.`);
    }

    if (fund.sourceType !== SOURCE_TYPES.GROWW) {
      errors.push(`${label}: sourceType must be ${SOURCE_TYPES.GROWW}.`);
    }

    if (!isValidGrowwMutualFundUrl(fund.sourceUrl)) {
      errors.push(
        `${label}: sourceUrl must be an approved Groww mutual fund URL.`
      );
    } else if (sourceUrls.has(fund.sourceUrl)) {
      errors.push(`${label}: duplicate source URL.`);
    } else {
      sourceUrls.add(fund.sourceUrl);
    }

    if (!Object.values(FUND_STATUSES).includes(fund.status)) {
      errors.push(`${label}: status must be active or inactive.`);
    }
  });

  if (errors.length > 0) {
    throw new FundRegistryValidationError(errors);
  }

  return funds;
}

export function isValidGrowwMutualFundUrl(value) {
  if (!isNonEmptyString(value)) {
    return false;
  }

  try {
    const url = new URL(value);
    return (
      url.origin === GROWW_MUTUAL_FUND_ORIGIN &&
      url.pathname.startsWith(GROWW_MUTUAL_FUND_PATH_PREFIX)
    );
  } catch {
    return false;
  }
}

function isNonEmptyString(value) {
  return typeof value === "string" && value.trim().length > 0;
}
