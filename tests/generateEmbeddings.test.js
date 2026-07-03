import assert from "node:assert/strict";
import test from "node:test";
import {
  applyQueryInstruction,
  createEmbeddingConfig,
  createEmbeddingGenerator,
  createHttpEmbeddingProvider,
  EmbeddingProviderError,
} from "../src/ingestion/generateEmbeddings.js";

function createChunk(id, textHash, text) {
  return {
    chunkId: id,
    text,
    embeddingText: text,
    textHash,
    chunkType: "field",
    fieldName: "nav",
  };
}

test("embedding config defaults to BGE base English v1.5", () => {
  const config = createEmbeddingConfig({});

  assert.equal(config.model, "BAAI/bge-base-en-v1.5");
  assert.equal(config.dimensions, 768);
  assert.equal(config.normalize, true);
  assert.match(config.queryInstruction, /searching relevant passages/);
});

test("embedding generator batches uncached chunks and preserves input order", async () => {
  const calls = [];
  const provider = {
    async embedTexts(texts, options) {
      calls.push({ texts, options });
      return texts.map((_, index) => [index + 1, index + 2, index + 3]);
    },
  };
  const generator = await createEmbeddingGenerator({
    config: {
      model: "BAAI/bge-base-en-v1.5",
      dimensions: 3,
      normalize: true,
      queryInstruction:
        "Represent this sentence for searching relevant passages:",
    },
    provider,
  });
  const chunks = [
    createChunk("chunk-1", "hash-1", "first"),
    createChunk("chunk-2", "hash-2", "second"),
  ];

  const embeddedChunks = await generator.embedChunks(chunks);

  assert.equal(calls.length, 1);
  assert.deepEqual(calls[0].texts, ["first", "second"]);
  assert.equal(calls[0].options.inputType, "passage");
  assert.deepEqual(
    embeddedChunks.map((chunk) => chunk.chunkId),
    ["chunk-1", "chunk-2"]
  );
  assert.deepEqual(embeddedChunks[0].embedding, [1, 2, 3]);
  assert.equal(
    embeddedChunks[0].embeddingMetadata.embeddingModel,
    "BAAI/bge-base-en-v1.5"
  );
});

test("embedding generator avoids provider calls for cached chunk text", async () => {
  let callCount = 0;
  const provider = {
    async embedTexts(texts) {
      callCount += 1;
      return texts.map(() => [1, 2, 3]);
    },
  };
  const generator = await createEmbeddingGenerator({
    config: {
      model: "BAAI/bge-base-en-v1.5",
      dimensions: 3,
      normalize: true,
      queryInstruction: "",
    },
    provider,
  });
  const chunks = [createChunk("chunk-1", "hash-1", "same")];

  await generator.embedChunks(chunks);
  await generator.embedChunks(chunks);

  assert.equal(callCount, 1);
});

test("query embedding applies BGE query instruction", async () => {
  let observedText = null;
  const provider = {
    async embedTexts(texts, options) {
      observedText = texts[0];
      assert.equal(options.inputType, "query");
      return [[1, 2, 3]];
    },
  };
  const generator = await createEmbeddingGenerator({
    config: {
      model: "BAAI/bge-base-en-v1.5",
      dimensions: 3,
      normalize: true,
      queryInstruction:
        "Represent this sentence for searching relevant passages:",
    },
    provider,
  });

  const result = await generator.embedQuery("What is the NAV?");

  assert.equal(
    observedText,
    "Represent this sentence for searching relevant passages: What is the NAV?"
  );
  assert.deepEqual(result.embedding, [1, 2, 3]);
});

test("HTTP embedding provider validates returned dimensions", async () => {
  const provider = createHttpEmbeddingProvider({
    endpoint: "https://embedding.example.test/embed",
    model: "BAAI/bge-base-en-v1.5",
    dimensions: 3,
    normalize: true,
    fetchImpl: async () => ({
      ok: true,
      status: 200,
      json: async () => ({
        embeddings: [[1, 2]],
      }),
    }),
  });

  await assert.rejects(
    () => provider.embedTexts(["short text"]),
    EmbeddingProviderError
  );
});

test("query instruction helper leaves passages untouched elsewhere", () => {
  assert.equal(
    applyQueryInstruction("What is the exit load?", "Represent:"),
    "Represent: What is the exit load?"
  );
  assert.equal(
    applyQueryInstruction("What is the exit load?", ""),
    "What is the exit load?"
  );
});
