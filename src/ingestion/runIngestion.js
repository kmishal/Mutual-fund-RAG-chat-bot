import { mkdir, writeFile } from "node:fs/promises";
import path from "node:path";
import { createMetadataStore } from "../storage/metadataStore.js";
import { createApprovedSourceSet, fetchFundSource } from "./fetchSources.js";
import { parseGrowwPage } from "./parseGrowwPage.js";

const DEFAULT_OUTPUT_DIR = "data/parsed";

export async function runSourceIngestion(options = {}) {
  const {
    metadataPath,
    outputDir = DEFAULT_OUTPUT_DIR,
    fetchImpl,
    retries = 1,
    timeoutMs = 15000,
    fundId = null,
  } = options;

  const store = createMetadataStore(metadataPath);

  try {
    const funds = store
      .listFunds()
      .filter((fund) => fund.status === "active")
      .filter((fund) => !fundId || fund.id === fundId);

    const approvedSourceUrls = createApprovedSourceSet(funds);
    await mkdir(outputDir, { recursive: true });

    const results = [];

    for (const fund of funds) {
      const fetchResult = await fetchFundSource(fund, {
        approvedSourceUrls,
        fetchImpl,
        retries,
        timeoutMs,
      });

      if (!fetchResult.ok) {
        results.push({
          fundId: fund.id,
          fundName: fund.name,
          sourceUrl: fund.sourceUrl,
          ok: false,
          status: fetchResult.status,
          fetchedAt: fetchResult.fetchedAt,
          outputPath: null,
          error: fetchResult.error,
        });
        continue;
      }

      const parsedDocument = parseGrowwPage({
        fund,
        html: fetchResult.html,
        fetchedAt: fetchResult.fetchedAt,
      });
      const outputPath = path.join(outputDir, `${fund.id}.json`);

      await writeFile(
        outputPath,
        `${JSON.stringify(parsedDocument, null, 2)}\n`,
        "utf8"
      );

      results.push({
        fundId: fund.id,
        fundName: fund.name,
        sourceUrl: fund.sourceUrl,
        ok: true,
        status: fetchResult.status,
        fetchedAt: fetchResult.fetchedAt,
        outputPath,
        error: null,
      });
    }

    return results;
  } finally {
    store.close();
  }
}
