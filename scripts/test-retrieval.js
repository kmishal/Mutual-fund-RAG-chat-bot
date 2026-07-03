import { createEmbeddingGenerator } from "../src/ingestion/generateEmbeddings.js";
import { createChromaVectorStore } from "../src/storage/chromaVectorStore.js";

async function main() {
  const query = process.argv[2] || "What is the NAV?";
  const fundId = process.argv[3]; // Optional

  console.log(`Querying: "${query}"`);
  if (fundId) {
    console.log(`Filtering by fundId: ${fundId}`);
  }
  console.log("Loading embedding model...");

  const embeddingGenerator = await createEmbeddingGenerator();
  const vectorStore = createChromaVectorStore({
    config: {
      baseUrl: "http://localhost:8000",
      collectionName: "mutual_fund_chunks",
      tenant: "default_tenant",
      database: "default_database",
    },
  });

  console.log("Generating query embedding...");
  const queryResult = await embeddingGenerator.embedQuery(query);

  console.log("Searching Chroma...");
  const results = await vectorStore.query({
    queryEmbedding: queryResult.embedding,
    fundId: fundId || undefined,
    topK: 3,
  });

  console.log(`\nFound ${results.length} results:\n`);

  for (const [index, result] of results.entries()) {
    console.log(
      `--- Result ${index + 1} (Score: ${result.score.toFixed(3)}) ---`
    );
    console.log(
      `Fund: ${result.metadata.fundName} (${result.metadata.fundId})`
    );
    console.log(
      `Type: ${result.metadata.chunkType} | Field: ${result.metadata.fieldName || "N/A"}`
    );
    console.log(`\nText:\n${result.text}`);
    console.log("\n");
  }
}

main().catch(console.error);
