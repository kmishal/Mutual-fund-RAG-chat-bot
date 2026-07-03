import assert from "node:assert/strict";
import test from "node:test";
import { createChromaVectorStore } from "../src/storage/chromaVectorStore.js";

function createEmbeddedChunk(overrides = {}) {
  return {
    chunkId: "dsp-multicap-fund_field_nav",
    fundId: "dsp-multicap-fund",
    fundName: "DSP Multicap Fund",
    sourceUrl: "https://groww.in/mutual-funds/dsp-multicap-fund-direct-growth",
    sourceType: "groww",
    status: "active",
    fetchedAt: "2026-07-02T00:00:00.000Z",
    parserVersion: "groww-parser-v1",
    chunkType: "field",
    chunkSubtype: null,
    fieldName: "nav",
    sectionName: null,
    sequenceNumber: 1,
    textHash: "hash-1",
    text: "Fund: DSP Multicap Fund\nField: NAV\nValue: Rs 14.25\nSource: Groww",
    embedding: [1, 2, 3],
    embeddingMetadata: {
      embeddingModel: "BAAI/bge-base-en-v1.5",
      embeddingDimensions: 3,
      normalized: true,
      embeddedAt: "2026-07-02T00:00:00.000Z",
    },
    ...overrides,
  };
}

const V2_COLLECTIONS_BASE =
  "/api/v2/tenants/default_tenant/databases/default_database/collections";

test("Chroma store creates collection, deletes fund chunks, and upserts vectors", async () => {
  const requests = [];
  const fetchImpl = async (url, options) => {
    requests.push({
      url,
      options,
      body: options.body ? JSON.parse(options.body) : null,
    });

    // GET collections list returns empty array (no existing collection)
    if (options.method === "GET") {
      return {
        ok: true,
        status: 200,
        json: async () => [],
      };
    }

    // POST to create collection
    if (url.endsWith(V2_COLLECTIONS_BASE)) {
      return {
        ok: true,
        status: 200,
        json: async () => ({ id: "collection-1", name: "mutual_fund_chunks" }),
      };
    }

    return {
      ok: true,
      status: 200,
      json: async () => ({}),
    };
  };
  const store = createChromaVectorStore({
    config: {
      baseUrl: "https://chroma.example.test",
      collectionName: "mutual_fund_chunks",
      tenant: "default_tenant",
      database: "default_database",
    },
    fetchImpl,
  });

  const result = await store.replaceFundChunks("dsp-multicap-fund", [
    createEmbeddedChunk(),
  ]);

  assert.equal(result.upserted, 1);
  // Request 0: GET collections list
  assert.equal(requests[0].options.method, "GET");
  // Request 1: POST create collection
  assert.ok(requests[1].url.endsWith(V2_COLLECTIONS_BASE));
  // Request 2: POST delete fund chunks
  assert.equal(requests[2].body.where.fundId, "dsp-multicap-fund");
  // Request 3: POST upsert
  assert.equal(requests[3].body.ids[0], "dsp-multicap-fund_field_nav");
  assert.deepEqual(requests[3].body.embeddings[0], [1, 2, 3]);
  assert.equal(requests[3].body.metadatas[0].fundId, "dsp-multicap-fund");
  assert.equal(requests[3].body.metadatas[0].fieldName, "nav");
  assert.equal(
    requests[3].body.metadatas[0].embeddingModel,
    "BAAI/bge-base-en-v1.5"
  );
});

test("Chroma query applies fund metadata filter and normalizes results", async () => {
  const requests = [];
  const fetchImpl = async (url, options) => {
    requests.push({
      url,
      options,
      body: options.body ? JSON.parse(options.body) : null,
    });

    return {
      ok: true,
      status: 200,
      json: async () => {
        // GET collections list returns an existing collection
        if (options.method === "GET") {
          return [{ id: "collection-1", name: "mutual_fund_chunks" }];
        }

        return {
          ids: [["chunk-1"]],
          documents: [["Fund: DSP Multicap Fund\nField: NAV\nValue: Rs 14.25"]],
          metadatas: [[{ fundId: "dsp-multicap-fund", fieldName: "nav" }]],
          distances: [[0.25]],
        };
      },
    };
  };
  const store = createChromaVectorStore({
    config: {
      baseUrl: "https://chroma.example.test",
      collectionName: "mutual_fund_chunks",
      tenant: "default_tenant",
      database: "default_database",
    },
    fetchImpl,
  });

  const results = await store.query({
    queryEmbedding: [1, 2, 3],
    fundId: "dsp-multicap-fund",
    topK: 3,
    where: {
      status: "active",
    },
  });

  const queryRequest = requests.at(-1);
  assert.equal(queryRequest.body.where.fundId, "dsp-multicap-fund");
  assert.equal(queryRequest.body.where.status, "active");
  assert.equal(queryRequest.body.n_results, 3);
  assert.deepEqual(results, [
    {
      id: "chunk-1",
      chunkId: "chunk-1",
      text: "Fund: DSP Multicap Fund\nField: NAV\nValue: Rs 14.25",
      metadata: {
        fundId: "dsp-multicap-fund",
        fieldName: "nav",
      },
      distance: 0.25,
      score: 0.8,
    },
  ]);
});
