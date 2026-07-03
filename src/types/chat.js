/**
 * @typedef {Object} ChatRequest
 * @property {string} message
 * @property {string | null | undefined} selectedFundId
 */

/**
 * @typedef {Object} SourceReference
 * @property {string} fundId
 * @property {string} fundName
 * @property {string} url
 */

export const CHAT_RESPONSE_TYPES = Object.freeze({
  ANSWER: "answer",
  REFUSAL: "refusal",
  CLARIFICATION: "clarification",
  UNAVAILABLE: "unavailable",
  ERROR: "error",
});

export const SAFETY_REASONS = Object.freeze({
  FACTUAL_FUND_QUESTION: "factual_fund_question",
  DISALLOWED_ADVICE: "disallowed_advice",
  DISALLOWED_PREDICTION: "disallowed_prediction",
  DISALLOWED_ACCOUNT_ACCESS: "disallowed_account_access",
  UNSUPPORTED_FUND: "unsupported_fund",
  AMBIGUOUS_FUND: "ambiguous_fund",
});
