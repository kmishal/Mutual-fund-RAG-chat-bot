export class EmbeddingConfigurationError extends Error {
  constructor(message) {
    super(message);
    this.name = "EmbeddingConfigurationError";
  }
}

export class EmbeddingProviderError extends Error {
  constructor(message) {
    super(message);
    this.name = "EmbeddingProviderError";
  }
}

const DEFAULT_MODEL = "BAAI/bge-base-en-v1.5";
const DEFAULT_ONNX_MODEL = "Xenova/bge-base-en-v1.5";
const DEFAULT_DIMENSIONS = 768;
const DEFAULT_NORMALIZE = true;
const DEFAULT_QUERY_INSTRUCTION =
  "Represent this sentence for searching relevant passages:";

export function createEmbeddingConfig(env = process.env) {
  return {
    model: env.BGE_EMBEDDING_MODEL || DEFAULT_MODEL,
    onnxModel: env.BGE_ONNX_MODEL || DEFAULT_ONNX_MODEL,
    dimensions: parseInteger(env.BGE_EMBEDDING_DIMENSIONS, DEFAULT_DIMENSIONS),
    normalize: parseBoolean(env.BGE_NORMALIZE_EMBEDDINGS, DEFAULT_NORMALIZE),
    queryInstruction: env.BGE_QUERY_INSTRUCTION || DEFAULT_QUERY_INSTRUCTION,
    endpoint: env.BGE_EMBEDDING_ENDPOINT || "",
    apiKey: env.BGE_EMBEDDING_API_KEY || "",
  };
}

// ---------------------------------------------------------------------------
// Local ONNX provider — runs BGE in-process via @huggingface/transformers
// ---------------------------------------------------------------------------

let cachedPipeline = null;
let cachedPipelineModel = null;

export async function createLocalEmbeddingProvider(options = {}) {
  const config = options.config || createEmbeddingConfig(options.env);
  const onnxModel = config.onnxModel || DEFAULT_ONNX_MODEL;
  const dimensions = config.dimensions || DEFAULT_DIMENSIONS;

  // Lazy-load @huggingface/transformers so unit tests with mock providers
  // don't need the package installed.
  const { pipeline: hfPipeline } = await import("@huggingface/transformers");

  // Reuse pipeline if same model is requested (model download is expensive)
  if (!cachedPipeline || cachedPipelineModel !== onnxModel) {
    cachedPipeline = await hfPipeline("feature-extraction", onnxModel, {
      dtype: "fp32",
    });
    cachedPipelineModel = onnxModel;
  }

  const extractor = cachedPipeline;

  return {
    async embedTexts(texts) {
      const results = [];
      // Process in small batches to avoid memory spikes
      const batchSize = 16;
      for (let i = 0; i < texts.length; i += batchSize) {
        const batch = texts.slice(i, i + batchSize);
        const output = await extractor(batch, {
          pooling: "mean",
          normalize: true,
        });
        const batchEmbeddings = output.tolist();
        results.push(...batchEmbeddings);
      }

      validateEmbeddings(results, {
        expectedCount: texts.length,
        dimensions,
      });

      return results;
    },
  };
}

// ---------------------------------------------------------------------------
// HTTP provider — kept for production use with external GPU endpoints
// ---------------------------------------------------------------------------

export function createConfiguredBgeEmbeddingProvider(options = {}) {
  const config = options.config || createEmbeddingConfig(options.env);

  if (!config.endpoint) {
    throw new EmbeddingConfigurationError(
      "BGE_EMBEDDING_ENDPOINT is required for HTTP embedding provider"
    );
  }

  return createHttpEmbeddingProvider({
    endpoint: config.endpoint,
    apiKey: config.apiKey,
    model: config.model,
    dimensions: config.dimensions,
    normalize: config.normalize,
    fetchImpl: options.fetchImpl,
  });
}

export function createHttpEmbeddingProvider({
  endpoint,
  apiKey = "",
  model,
  dimensions,
  normalize,
  fetchImpl = fetch,
}) {
  if (!endpoint) {
    throw new EmbeddingConfigurationError("Embedding endpoint is required");
  }

  return {
    async embedTexts(texts, options = {}) {
      const response = await fetchImpl(endpoint, {
        method: "POST",
        headers: {
          "content-type": "application/json",
          ...(apiKey ? { authorization: `Bearer ${apiKey}` } : {}),
        },
        body: JSON.stringify({
          model,
          input: texts,
          normalize,
          dimensions,
          inputType: options.inputType || "passage",
        }),
      });

      if (!response.ok) {
        throw new EmbeddingProviderError(
          `Embedding provider failed with HTTP ${response.status}`
        );
      }

      const payload = await response.json();
      const embeddings = extractEmbeddings(payload);
      validateEmbeddings(embeddings, {
        expectedCount: texts.length,
        dimensions,
      });
      return embeddings;
    },
  };
}

// ---------------------------------------------------------------------------
// Embedding generator — selects local or HTTP provider automatically
// ---------------------------------------------------------------------------

export async function createEmbeddingGenerator(options = {}) {
  const config = options.config || createEmbeddingConfig(options.env);

  let provider = options.provider;
  if (!provider) {
    if (config.endpoint) {
      // Use HTTP provider when an endpoint is explicitly configured
      provider = createConfiguredBgeEmbeddingProvider({
        config,
        fetchImpl: options.fetchImpl,
      });
    } else {
      // Default: run BGE locally via ONNX
      provider = await createLocalEmbeddingProvider({ config });
    }
  }

  const cache = options.cache || new Map();

  return {
    config,

    async embedChunks(chunks) {
      const uncached = [];
      const embeddedChunks = [];

      for (const chunk of chunks) {
        const cacheKey = buildCacheKey(chunk, config);
        const cachedEmbedding = cache.get(cacheKey);

        if (cachedEmbedding) {
          embeddedChunks.push(attachEmbedding(chunk, cachedEmbedding, config));
          continue;
        }

        uncached.push({
          chunk,
          cacheKey,
        });
      }

      if (uncached.length > 0) {
        const embeddings = await provider.embedTexts(
          uncached.map(({ chunk }) => chunk.embeddingText || chunk.text),
          { inputType: "passage" }
        );

        for (const [index, item] of uncached.entries()) {
          const embedding = embeddings[index];
          cache.set(item.cacheKey, embedding);
          embeddedChunks.push(attachEmbedding(item.chunk, embedding, config));
        }
      }

      return sortLikeInput(chunks, embeddedChunks);
    },

    async embedQuery(query) {
      const queryText = applyQueryInstruction(query, config.queryInstruction);
      const [embedding] = await provider.embedTexts([queryText], {
        inputType: "query",
      });
      validateEmbeddings([embedding], {
        expectedCount: 1,
        dimensions: config.dimensions,
      });
      return {
        text: queryText,
        embedding,
        embeddingModel: config.model,
        embeddingDimensions: config.dimensions,
        normalized: config.normalize,
      };
    },
  };
}

export function applyQueryInstruction(query, instruction) {
  const normalizedQuery = String(query || "").trim();
  const normalizedInstruction = String(instruction || "").trim();

  if (!normalizedInstruction) {
    return normalizedQuery;
  }

  return `${normalizedInstruction} ${normalizedQuery}`.trim();
}

function attachEmbedding(chunk, embedding, config) {
  return {
    ...chunk,
    embedding,
    embeddingMetadata: {
      embeddingModel: config.model,
      embeddingDimensions: config.dimensions,
      normalized: config.normalize,
      textHash: chunk.textHash,
      embeddedAt: new Date().toISOString(),
    },
  };
}

function buildCacheKey(chunk, config) {
  return [
    config.model,
    config.dimensions,
    config.normalize ? "normalized" : "raw",
    chunk.textHash,
  ].join(":");
}

function extractEmbeddings(payload) {
  if (Array.isArray(payload) && Array.isArray(payload[0])) {
    return payload;
  }

  if (Array.isArray(payload?.embeddings)) {
    return payload.embeddings;
  }

  if (Array.isArray(payload?.data)) {
    return payload.data.map((item) => item.embedding);
  }

  throw new EmbeddingProviderError(
    "Embedding provider response did not include embeddings"
  );
}

export function validateEmbeddings(embeddings, { expectedCount, dimensions }) {
  if (!Array.isArray(embeddings) || embeddings.length !== expectedCount) {
    throw new EmbeddingProviderError("Embedding provider returned wrong count");
  }

  for (const embedding of embeddings) {
    if (!Array.isArray(embedding)) {
      throw new EmbeddingProviderError("Embedding must be an array");
    }

    if (dimensions && embedding.length !== dimensions) {
      throw new EmbeddingProviderError(
        `Embedding dimension ${embedding.length} did not match expected ${dimensions}`
      );
    }

    if (embedding.some((value) => typeof value !== "number")) {
      throw new EmbeddingProviderError("Embedding values must be numbers");
    }
  }
}

function sortLikeInput(inputChunks, embeddedChunks) {
  const byChunkId = new Map(
    embeddedChunks.map((chunk) => [chunk.chunkId, chunk])
  );
  return inputChunks.map((chunk) => byChunkId.get(chunk.chunkId));
}

function parseInteger(value, fallback) {
  const parsed = Number.parseInt(value, 10);
  return Number.isFinite(parsed) ? parsed : fallback;
}

function parseBoolean(value, fallback) {
  if (value === undefined || value === null || value === "") {
    return fallback;
  }

  return ["1", "true", "yes", "on"].includes(String(value).toLowerCase());
}
