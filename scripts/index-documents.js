#!/usr/bin/env node

import { indexParsedDocuments } from "../src/ingestion/indexDocuments.js";
import { getMetadataPath } from "../src/storage/metadataStore.js";

const args = parseArgs(process.argv.slice(2));

try {
  const summary = await indexParsedDocuments({
    metadataPath: args.metadataPath || getMetadataPath(),
    inputDir: args.inputDir || "data/parsed",
    fundId: args.fundId || null,
  });

  for (const result of summary.results) {
    const status = result.ok ? "indexed" : "skipped";
    const detail = result.ok
      ? `${result.chunkCount} chunks, ${result.upserted} upserted`
      : result.error;
    console.log(`${status}: ${result.fundId} (${detail})`);
  }

  console.log(
    `done: ${summary.totalFunds} funds, ${summary.totalChunks} chunks, ${summary.totalUpserted} upserted`
  );
} catch (error) {
  console.error(error);
  process.exitCode = 1;
}

function parseArgs(argv) {
  const args = {};

  for (let index = 0; index < argv.length; index += 1) {
    const arg = argv[index];
    const next = argv[index + 1];

    if (arg === "--metadata-path") {
      args.metadataPath = next;
      index += 1;
    } else if (arg === "--input-dir") {
      args.inputDir = next;
      index += 1;
    } else if (arg === "--fund-id") {
      args.fundId = next;
      index += 1;
    }
  }

  return args;
}
