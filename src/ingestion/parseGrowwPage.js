import * as cheerio from "cheerio";

const FIELD_DEFINITIONS = Object.freeze({
  category: ["category", "fund category"],
  riskLevel: ["riskometer", "risk level", "risk"],
  nav: ["nav", "net asset value"],
  expenseRatio: ["expense ratio", "ter"],
  exitLoad: ["exit load"],
  fundManager: ["fund manager", "fund managers", "manager"],
  benchmark: ["benchmark", "benchmark index"],
  taxCategory: ["tax category", "taxation", "tax"],
  lockInRules: ["lock-in", "lock in", "lock-in period", "lock in period"],
  topHoldings: ["top holdings", "holdings"],
  schemeDetails: ["scheme details", "scheme information"],
});

const FIELD_KEYS = Object.keys(FIELD_DEFINITIONS);

export function parseGrowwPage({ fund, html, fetchedAt }) {
  const $ = cheerio.load(html);
  removeNonContentElements($);

  const normalizedText = normalizeText($("body").text());

  return {
    fundId: fund.id,
    fundName: fund.name,
    sourceUrl: fund.sourceUrl,
    fetchedAt,
    fields: extractFields($, normalizedText, fund),
    textSections: extractTextSections($, normalizedText),
  };
}

function extractFields($, normalizedText, fund) {
  return FIELD_KEYS.reduce((fields, fieldKey) => {
    const dataFieldValue = extractDataFieldValue($, fieldKey);
    const growwTextValue =
      dataFieldValue || extractGrowwTextValue(normalizedText, fieldKey, fund);
    const labelValue = growwTextValue || extractLabelValue($, fieldKey);
    const textValue =
      labelValue || extractInlineTextValue(normalizedText, fieldKey);
    fields[fieldKey] = textValue || null;
    return fields;
  }, {});
}

function extractDataFieldValue($, fieldKey) {
  const value = $(`[data-mf-field="${fieldKey}"]`).first().text();
  return normalizeText(value) || null;
}

function extractLabelValue($, fieldKey) {
  const labels = FIELD_DEFINITIONS[fieldKey].map(normalizeLabel);
  let match = null;

  $("body *").each((_, element) => {
    if (match) {
      return false;
    }

    const current = $(element);
    const ownText = normalizeText(
      current.clone().children().remove().end().text()
    );

    if (!labels.includes(normalizeLabel(ownText))) {
      return;
    }

    const nextText = normalizeText(current.next().text());
    if (nextText) {
      match = nextText;
      return false;
    }

    const parentText = normalizeText(current.parent().text());
    const stripped = stripLabelPrefix(parentText, ownText);
    if (stripped) {
      match = stripped;
      return false;
    }
  });

  return match;
}

function extractInlineTextValue(text, fieldKey) {
  for (const label of FIELD_DEFINITIONS[fieldKey]) {
    const escapedLabel = escapeRegExp(label);
    const pattern = new RegExp(
      `(?:^|[\\n|])\\s*${escapedLabel}\\s*[:\\-]?\\s*([^\\n|]+)`,
      "i"
    );
    const match = text.match(pattern);

    if (match?.[1]) {
      return normalizeText(match[1]);
    }
  }

  return null;
}

function extractGrowwTextValue(text, fieldKey, fund) {
  if (!text) {
    return null;
  }

  switch (fieldKey) {
    case "category":
      return firstMatch(text, [
        /Direct Growth is a ([^.]+? Mutual Fund Scheme) launched/i,
      ]);
    case "riskLevel":
      return firstMatch(text, [/Direct Growth is rated ([^.]+? risk)\./i]);
    case "nav":
      return firstMatch(text, [
        /NAV:\s*[^₹R]*(₹[\d,]+(?:\.\d+)?)/i,
        /Latest NAV as of [^.]+? is (₹[\d,]+(?:\.\d+)?)/i,
        /NAV:\s*[^R]*(Rs\.?\s*[\d,]+(?:\.\d+)?)/i,
      ]);
    case "expenseRatio":
      return firstMatch(text, [/Expense ratio\s*([\d.]+%)/i]);
    case "exitLoad":
      return cleanExitLoad(
        firstMatch(text, [
          /Exit load, stamp duty and taxExit load(.+?)(?:Stamp duty|Tax implication)/i,
          /Direct Growth is rated [^.]+?\.\s*[^.;]*?(Exit load[^.;]+\.?)/i,
        ])
      );
    case "fundManager":
      return firstMatch(text, [
        /([A-Z][A-Za-z .'-]+?) is the Current Fund Manager of/i,
      ]);
    case "benchmark":
      return firstMatch(text, [
        /Fund benchmark(.+?)(?:Scheme Information Document|Fund house)/i,
      ]);
    case "taxCategory":
      return firstMatch(text, [
        /Tax implication(.+?)(?:Check past data|Compare similar funds|$)/i,
      ]);
    case "lockInRules":
      return firstMatch(text, [
        /(lock-?in(?: period)?[^.;]*\.)/i,
        fund.name.toLowerCase().includes("elss")
          ? /(ELSS[^.;]*(?:lock-?in|tax saver)[^.;]*\.)/i
          : null,
      ]);
    case "topHoldings":
      return cleanHoldings(
        firstMatch(text, [
          /Holdings \(\d+\)NameSectorInstrumentsAssets(.+?)(?:See All|Minimum investments)/i,
        ])
      );
    case "schemeDetails":
      return firstMatch(text, [
        /Investment Objective(.+?)(?:Fund benchmark|Scheme Information Document)/i,
        new RegExp(`About ${escapeRegExp(fund.name)} Direct Growth(.+?);`, "i"),
      ]);
    default:
      return null;
  }
}

function firstMatch(text, patterns) {
  for (const pattern of patterns.filter(Boolean)) {
    const match = text.match(pattern);
    const value = normalizeText(match?.[1]);

    if (value) {
      return value;
    }
  }

  return null;
}

function cleanExitLoad(value) {
  if (!value) {
    return null;
  }

  return normalizeText(value.replace(/^Exit load/i, "Exit load"));
}

function cleanHoldings(value) {
  if (!value) {
    return null;
  }

  return normalizeText(value)
    .replace(/([a-z])([A-Z])/g, "$1; $2")
    .slice(0, 1000);
}

function extractTextSections($, normalizedText) {
  const sections = [];

  $("[data-mf-section]").each((_, element) => {
    const section = $(element);
    const sectionId = section.attr("data-mf-section") || "section";
    const title =
      normalizeText(section.find("h1,h2,h3").first().text()) ||
      titleize(sectionId);
    const text = normalizeText(section.text());

    if (text) {
      sections.push({
        section: normalizeSectionId(sectionId),
        title,
        text,
      });
    }
  });

  if (sections.length === 0 && normalizedText) {
    sections.push({
      section: "overview",
      title: "Fund overview",
      text: normalizedText,
    });
  }

  return sections;
}

function removeNonContentElements($) {
  $("script, style, noscript, nav, header, footer, svg").remove();
}

function stripLabelPrefix(text, label) {
  const stripped = text.replace(
    new RegExp(`^${escapeRegExp(label)}\\s*`, "i"),
    ""
  );
  return normalizeText(stripped);
}

function normalizeText(value) {
  return String(value || "")
    .replace(/\u00a0/g, " ")
    .replace(/[ \t\r\f\v]+/g, " ")
    .replace(/\n\s+/g, "\n")
    .trim();
}

function normalizeLabel(value) {
  return normalizeText(value)
    .toLowerCase()
    .replace(/[:-]+$/g, "");
}

function normalizeSectionId(value) {
  return String(value || "section")
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "");
}

function titleize(value) {
  return normalizeSectionId(value)
    .split("_")
    .filter(Boolean)
    .map((part) => `${part[0]?.toUpperCase() || ""}${part.slice(1)}`)
    .join(" ");
}

function escapeRegExp(value) {
  return String(value).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}
