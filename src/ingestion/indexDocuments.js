import { readdir, readFile } from "node:fs/promises";
import path from "node:path";
import { chunkParsedDocument } from "./chunkDocuments.js";
import { createEmbeddingGenerator } from "./generateEmbeddings.js";
import {
  createMetadataStore,
  getMetadataPath,
} from "../storage/metadataStore.js";
import { createChromaVectorStore } from "../storage/chromaVectorStore.js";

const DEFAULT_INPUT_DIR = "data/parsed";

export async function indexParsedDocuments(options = {}) {
  const {
    inputDir = DEFAULT_INPUT_DIR,
    metadataPath = getMetadataPath(),
    fundId = null,
    embeddingGenerator = await createEmbeddingGenerator(options),
    vectorStore = createChromaVectorStore(options),
  } = options;

  const store = createMetadataStore(metadataPath);

  try {
    const funds = store
      .listFunds()
      .filter((fund) => fund.status === "active")
      .filter((fund) => !fundId || fund.id === fundId);
    const results = [];

    for (const fund of funds) {
      const parsedPath = path.join(inputDir, `${fund.id}.json`);
      const parsedDocument = await readParsedDocument(parsedPath);

      if (!parsedDocument) {
        results.push({
          fundId: fund.id,
          fundName: fund.name,
          ok: false,
          parsedPath,
          chunkCount: 0,
          upserted: 0,
          error: "Parsed document not found",
        });
        continue;
      }

      const chunks = chunkParsedDocument(parsedDocument, { fund });
      const embeddedChunks = await embeddingGenerator.embedChunks(chunks);
      const vectorResult = await vectorStore.replaceFundChunks(
        fund.id,
        embeddedChunks
      );

      results.push({
        fundId: fund.id,
        fundName: fund.name,
        ok: true,
        parsedPath,
        chunkCount: chunks.length,
        upserted: vectorResult.upserted,
        error: null,
      });
    }

    return {
      inputDir,
      indexedAt: new Date().toISOString(),
      results,
      totalFunds: results.length,
      totalChunks: results.reduce((sum, result) => sum + result.chunkCount, 0),
      totalUpserted: results.reduce((sum, result) => sum + result.upserted, 0),
    };
  } finally {
    store.close();
  }
}

export async function listParsedDocumentPaths(inputDir = DEFAULT_INPUT_DIR) {
  const files = await readdir(inputDir);
  return files
    .filter((file) => file.endsWith(".json"))
    .sort()
    .map((file) => path.join(inputDir, file));
}

async function readParsedDocument(parsedPath) {
  try {
    return JSON.parse(await readFile(parsedPath, "utf8"));
  } catch (error) {
    if (error.code === "ENOENT") {
      return null;
    }

    throw error;
  }
}
