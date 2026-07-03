import { createHash } from "node:crypto";

export const DEFAULT_PARSER_VERSION = "groww-parser-v1";
export const DEFAULT_SOURCE_TYPE = "groww";
export const DEFAULT_STATUS = "active";

const FIELD_LABELS = Object.freeze({
  category: "Category",
  riskLevel: "Risk Level",
  nav: "NAV",
  expenseRatio: "Expense Ratio",
  exitLoad: "Exit Load",
  fundManager: "Fund Manager",
  benchmark: "Benchmark",
  taxCategory: "Tax Category",
  lockInRules: "Lock-in Rules",
  topHoldings: "Top Holdings",
  schemeDetails: "Scheme Details",
});

const FIELD_ORDER = Object.freeze(Object.keys(FIELD_LABELS));
const OVERVIEW_MAX_TOKENS = 700;
const OVERVIEW_OVERLAP_TOKENS = 100;
const HOLDINGS_GROUP_SIZE = 10;
const LOW_VALUE_PATTERNS = [
  /^stocksinvest in stocks/i,
  /^invest in stocks/i,
  /^track returns/i,
  /^download app/i,
];

const SECTION_ANCHORS = Object.freeze([
  {
    sectionName: "about",
    labels: ["About {fundName}", "{fundName} Direct Growth"],
  },
  {
    sectionName: "scheme_details",
    labels: ["Investment Objective", "Scheme details", "Scheme Information"],
  },
  {
    sectionName: "benchmark",
    labels: ["Fund benchmark", "Benchmark"],
  },
  {
    sectionName: "fund_management",
    labels: ["Fund management", "Fund manager", "Current Fund Manager"],
  },
  {
    sectionName: "exit_load",
    labels: ["Exit load", "Exit load, stamp duty and tax"],
  },
  {
    sectionName: "tax_implications",
    labels: ["Tax implication", "Tax implications", "Tax category"],
  },
  {
    sectionName: "holdings",
    labels: ["Holdings", "Top holdings"],
  },
  {
    sectionName: "minimum_investments",
    labels: ["Minimum investments", "Minimum investment"],
  },
  {
    sectionName: "returns",
    labels: ["Returns", "Past returns"],
  },
]);

export function chunkParsedDocument(parsedDocument, options = {}) {
  validateParsedDocument(parsedDocument);

  const fund = options.fund || {};
  const baseMetadata = {
    fundId: parsedDocument.fundId,
    fundName: parsedDocument.fundName,
    sourceUrl: parsedDocument.sourceUrl,
    sourceType:
      parsedDocument.sourceType || fund.sourceType || DEFAULT_SOURCE_TYPE,
    fetchedAt: parsedDocument.fetchedAt,
    parserVersion: options.parserVersion || DEFAULT_PARSER_VERSION,
    status: fund.status || parsedDocument.status || DEFAULT_STATUS,
  };

  return [
    ...createFieldChunks(parsedDocument.fields || {}, baseMetadata),
    ...createOverviewChunks(parsedDocument.textSections || [], baseMetadata),
  ];
}

function createFieldChunks(fields, baseMetadata) {
  const chunks = [];

  for (const fieldName of FIELD_ORDER) {
    const value = normalizeText(fields[fieldName]);
    if (!value) {
      continue;
    }

    if (fieldName === "topHoldings") {
      chunks.push(...createHoldingsChunks(value, baseMetadata));
      continue;
    }

    chunks.push(
      buildChunk({
        ...baseMetadata,
        chunkId: `${baseMetadata.fundId}_field_${fieldName}`,
        chunkType: "field",
        fieldName,
        sectionName: null,
        sequenceNumber: 1,
        text: buildFieldText({
          fundName: baseMetadata.fundName,
          fieldName,
          value,
        }),
      })
    );
  }

  return chunks;
}

function createHoldingsChunks(value, baseMetadata) {
  const entries = extractHoldingEntries(value);
  const groups = entries.length
    ? groupItems(entries, HOLDINGS_GROUP_SIZE)
    : splitTextByApproxTokens(value, 120, 0);

  return groups.map((group, index) => {
    const sequenceNumber = index + 1;
    const valueText = Array.isArray(group) ? group.join("\n") : group;
    const chunkId =
      sequenceNumber === 1
        ? `${baseMetadata.fundId}_field_topHoldings`
        : `${baseMetadata.fundId}_field_topHoldings_${padSequence(sequenceNumber)}`;

    return buildChunk({
      ...baseMetadata,
      chunkId,
      chunkType: "field",
      chunkSubtype: "holdings",
      fieldName: "topHoldings",
      sectionName: null,
      sequenceNumber,
      text: buildFieldText({
        fundName: baseMetadata.fundName,
        fieldName: "topHoldings",
        value: valueText,
      }),
    });
  });
}

function createOverviewChunks(textSections, baseMetadata) {
  const chunks = [];

  for (const textSection of textSections) {
    const rawText = normalizeText(textSection.text);
    if (!rawText) {
      continue;
    }

    const cleanedText = cleanOverviewText(rawText, baseMetadata.fundName);
    const semanticSections = extractSemanticSections(
      cleanedText,
      baseMetadata.fundName
    );
    const sections = semanticSections.length
      ? semanticSections
      : [
          {
            sectionName: normalizeSectionName(
              textSection.section || "overview"
            ),
            text: cleanedText,
          },
        ];

    for (const section of sections) {
      if (!isUsefulOverviewText(section.text, baseMetadata.fundName)) {
        continue;
      }

      const parts = splitTextByApproxTokens(
        section.text,
        OVERVIEW_MAX_TOKENS,
        OVERVIEW_OVERLAP_TOKENS
      );

      for (const [index, part] of parts.entries()) {
        const sequenceNumber = index + 1;
        const sectionName = normalizeSectionName(section.sectionName);

        chunks.push(
          buildChunk({
            ...baseMetadata,
            chunkId: `${baseMetadata.fundId}_section_${sectionName}_${padSequence(sequenceNumber)}`,
            chunkType: "section",
            fieldName: null,
            sectionName,
            sequenceNumber,
            text: buildSectionText({
              fundName: baseMetadata.fundName,
              sectionName,
              value: part,
            }),
          })
        );
      }
    }
  }

  return chunks;
}

function buildChunk({
  chunkId,
  fundId,
  fundName,
  sourceUrl,
  sourceType,
  fetchedAt,
  parserVersion,
  status,
  chunkType,
  chunkSubtype = null,
  fieldName,
  sectionName,
  sequenceNumber,
  text,
}) {
  const normalizedText = normalizeText(text);

  return {
    id: chunkId,
    chunkId,
    fundId,
    fundName,
    sourceUrl,
    sourceType,
    fetchedAt,
    parserVersion,
    status,
    chunkType,
    chunkSubtype,
    fieldName,
    sectionName,
    sequenceNumber,
    text: normalizedText,
    embeddingText: normalizedText,
    textHash: hashText(normalizedText),
  };
}

function buildFieldText({ fundName, fieldName, value }) {
  return [
    `Fund: ${fundName}`,
    `Field: ${FIELD_LABELS[fieldName] || titleize(fieldName)}`,
    `Value: ${value}`,
    "Source: Groww",
  ].join("\n");
}

function buildSectionText({ fundName, sectionName, value }) {
  return [
    `Fund: ${fundName}`,
    `Section: ${titleize(sectionName)}`,
    `Content: ${value}`,
    "Source: Groww",
  ].join("\n");
}

function cleanOverviewText(text, fundName) {
  const normalized = normalizeText(text);
  const startIndex = findFirstMeaningfulIndex(normalized, fundName);
  const trimmed = startIndex > 0 ? normalized.slice(startIndex) : normalized;

  return normalizeText(
    trimmed
      .replace(
        /StocksInvest in Stocks.*?(?=About|Investment Objective|NAV:)/i,
        ""
      )
      .replace(/Download App|Open Demat Account|Get started/gi, " ")
      .replace(/\bSee All\b/gi, " ")
  );
}

function extractSemanticSections(text, fundName) {
  if (!text) {
    return [];
  }

  const anchors = [];

  for (const anchor of SECTION_ANCHORS) {
    const index = findAnchorIndex(text, anchor.labels, fundName);

    if (index >= 0) {
      anchors.push({
        sectionName: anchor.sectionName,
        index,
      });
    }
  }

  anchors.sort((left, right) => left.index - right.index);

  const uniqueAnchors = anchors.filter((anchor, index) => {
    const previous = anchors[index - 1];
    return !previous || anchor.index - previous.index > 20;
  });

  return uniqueAnchors
    .map((anchor, index) => {
      const nextAnchor = uniqueAnchors[index + 1];
      return {
        sectionName: anchor.sectionName,
        text: normalizeText(text.slice(anchor.index, nextAnchor?.index)),
      };
    })
    .filter((section) => section.text.length > 0);
}

function extractHoldingEntries(value) {
  const normalized = normalizeText(value)
    .replace(/%([A-Z])/g, "%; $1")
    .replace(/(Equity|Debt|Cash)(\d)/gi, "$1 $2");

  const segments = normalized
    .split(";")
    .map((segment) => normalizeText(segment))
    .filter(Boolean);

  if (segments.length >= 3) {
    const grouped = [];

    for (let index = 0; index + 2 < segments.length; index += 3) {
      const allocationSegment = segments[index + 2];

      if (!/\d+(?:\.\d+)?%/.test(allocationSegment)) {
        return splitHoldingsByPercent(normalized);
      }

      grouped.push(
        `${segments[index]}; ${segments[index + 1]}; ${allocationSegment}`
      );
    }

    if (grouped.length > 0) {
      return grouped;
    }
  }

  return splitHoldingsByPercent(normalized);
}

function splitHoldingsByPercent(value) {
  return (
    normalizeText(value)
      .match(/[^%]+?\d+(?:\.\d+)?%/g)
      ?.map((entry) => normalizeText(entry.replace(/^;\s*/, "")))
      .filter(Boolean) || []
  );
}

function splitTextByApproxTokens(text, maxTokens, overlapTokens) {
  const sentences = normalizeText(text)
    .split(/(?<=[.!?;])\s+/)
    .map((sentence) => normalizeText(sentence))
    .filter(Boolean);

  if (countTokens(text) <= maxTokens) {
    return [normalizeText(text)];
  }

  if (sentences.length <= 1) {
    return splitWordsByApproxTokens(text, maxTokens, overlapTokens);
  }

  const chunks = [];
  let currentSentences = [];
  let currentTokenCount = 0;

  for (const sentence of sentences) {
    const sentenceTokenCount = countTokens(sentence);
    const shouldFlush =
      currentSentences.length > 0 &&
      currentTokenCount + sentenceTokenCount > maxTokens;

    if (shouldFlush) {
      chunks.push(currentSentences.join(" "));
      const overlapText = getOverlapText(
        currentSentences.join(" "),
        overlapTokens
      );
      currentSentences = overlapText ? [overlapText] : [];
      currentTokenCount = countTokens(overlapText);
    }

    currentSentences.push(sentence);
    currentTokenCount += sentenceTokenCount;
  }

  if (currentSentences.length > 0) {
    chunks.push(currentSentences.join(" "));
  }

  return chunks.map(normalizeText).filter(Boolean);
}

function getOverlapText(text, overlapTokens) {
  if (!overlapTokens) {
    return "";
  }

  const tokens = text.split(/\s+/).filter(Boolean);
  return tokens.slice(Math.max(0, tokens.length - overlapTokens)).join(" ");
}

function splitWordsByApproxTokens(text, maxTokens, overlapTokens) {
  const tokens = normalizeText(text).split(/\s+/).filter(Boolean);
  const chunks = [];
  const step = Math.max(1, maxTokens - overlapTokens);

  for (let index = 0; index < tokens.length; index += step) {
    chunks.push(tokens.slice(index, index + maxTokens).join(" "));
  }

  return chunks;
}

function groupItems(items, groupSize) {
  const groups = [];

  for (let index = 0; index < items.length; index += groupSize) {
    groups.push(items.slice(index, index + groupSize));
  }

  return groups;
}

function findFirstMeaningfulIndex(text, fundName) {
  const labels = [
    `About ${fundName}`,
    `${fundName} Direct Growth`,
    fundName,
    "Investment Objective",
    "Fund benchmark",
    "NAV:",
  ];

  return labels.reduce((bestIndex, label) => {
    const index = indexOfInsensitive(text, label);
    if (index < 0) {
      return bestIndex;
    }

    return bestIndex < 0 ? index : Math.min(bestIndex, index);
  }, -1);
}

function findAnchorIndex(text, labels, fundName) {
  return labels.reduce((bestIndex, labelTemplate) => {
    const label = labelTemplate.replace("{fundName}", fundName);
    const index = indexOfInsensitive(text, label);

    if (index < 0) {
      return bestIndex;
    }

    return bestIndex < 0 ? index : Math.min(bestIndex, index);
  }, -1);
}

function isUsefulOverviewText(text, fundName) {
  const normalized = normalizeText(text);

  if (normalized.length < 40) {
    return false;
  }

  if (LOW_VALUE_PATTERNS.some((pattern) => pattern.test(normalized))) {
    return false;
  }

  return new RegExp(escapeRegExp(fundName), "i").test(normalized)
    ? true
    : /(mutual fund|scheme|expense|benchmark|holdings|manager|risk|nav|tax|load)/i.test(
        normalized
      );
}

function normalizeText(value) {
  return String(value || "")
    .replace(/\u00a0/g, " ")
    .replace(/[ \t\r\f\v]+/g, " ")
    .replace(/\n\s+/g, "\n")
    .trim();
}

function normalizeSectionName(value) {
  return String(value || "section")
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "");
}

function titleize(value) {
  return normalizeSectionName(value)
    .split("_")
    .filter(Boolean)
    .map((part) => `${part[0]?.toUpperCase() || ""}${part.slice(1)}`)
    .join(" ");
}

function padSequence(value) {
  return String(value).padStart(3, "0");
}

function countTokens(value) {
  return String(value || "")
    .split(/\s+/)
    .filter(Boolean).length;
}

function hashText(text) {
  return createHash("sha256").update(text).digest("hex");
}

function indexOfInsensitive(text, searchValue) {
  return text.toLowerCase().indexOf(String(searchValue || "").toLowerCase());
}

function escapeRegExp(value) {
  return String(value).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function validateParsedDocument(parsedDocument) {
  if (!parsedDocument || typeof parsedDocument !== "object") {
    throw new TypeError("Parsed document must be an object");
  }

  for (const field of ["fundId", "fundName", "sourceUrl", "fetchedAt"]) {
    if (!parsedDocument[field]) {
      throw new TypeError(`Parsed document is missing ${field}`);
    }
  }
}
