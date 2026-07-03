export class ChromaConfigurationError extends Error {
  constructor(message) {
    super(message);
    this.name = "ChromaConfigurationError";
  }
}

export class ChromaStoreError extends Error {
  constructor(message) {
    super(message);
    this.name = "ChromaStoreError";
  }
}

const DEFAULT_COLLECTION_NAME = "mutual_fund_chunks";
const DEFAULT_TENANT = "default_tenant";
const DEFAULT_DATABASE = "default_database";

export function createChromaConfig(env = process.env) {
  return {
    baseUrl: env.CHROMA_URL || "",
    collectionName: env.CHROMA_COLLECTION_NAME || DEFAULT_COLLECTION_NAME,
    tenant: env.CHROMA_TENANT || DEFAULT_TENANT,
    database: env.CHROMA_DATABASE || DEFAULT_DATABASE,
  };
}

export function createChromaVectorStore(options = {}) {
  const config = options.config || createChromaConfig(options.env);
  const fetchImpl = options.fetchImpl || fetch;
  let collectionId = options.collectionId || null;

  if (!config.baseUrl) {
    throw new ChromaConfigurationError("CHROMA_URL is required");
  }

  const collectionsBase = `/api/v2/tenants/${encodeURIComponent(config.tenant)}/databases/${encodeURIComponent(config.database)}/collections`;

  return {
    async ensureCollection() {
      if (collectionId) {
        return collectionId;
      }

      const allCollections = await requestJson(fetchImpl, {
        baseUrl: config.baseUrl,
        path: collectionsBase,
        method: "GET",
      });

      const existing = Array.isArray(allCollections)
        ? allCollections.find((c) => c.name === config.collectionName)
        : null;

      if (existing) {
        collectionId = existing.id || existing.name || config.collectionName;
        return collectionId;
      }

      const created = await requestJson(fetchImpl, {
        baseUrl: config.baseUrl,
        path: collectionsBase,
        method: "POST",
        body: {
          name: config.collectionName,
          metadata: {
            purpose: "mutual_fund_rag_chunks",
          },
        },
      });

      collectionId = created.id || created.name || config.collectionName;
      return collectionId;
    },

    async upsertChunks(chunks) {
      if (!chunks.length) {
        return { upserted: 0 };
      }

      const activeCollectionId = await this.ensureCollection();
      await requestJson(fetchImpl, {
        baseUrl: config.baseUrl,
        path: `${collectionsBase}/${encodeURIComponent(activeCollectionId)}/upsert`,
        method: "POST",
        body: buildUpsertPayload(chunks),
      });

      return { upserted: chunks.length };
    },

    async deleteFundChunks(fundId) {
      const activeCollectionId = await this.ensureCollection();
      await requestJson(fetchImpl, {
        baseUrl: config.baseUrl,
        path: `${collectionsBase}/${encodeURIComponent(activeCollectionId)}/delete`,
        method: "POST",
        body: {
          where: {
            fundId,
          },
        },
      });

      return { deletedWhere: { fundId } };
    },

    async replaceFundChunks(fundId, chunks) {
      await this.deleteFundChunks(fundId);
      return this.upsertChunks(chunks);
    },

    async query({ queryEmbedding, fundId, topK = 5, where = {} }) {
      const activeCollectionId = await this.ensureCollection();
      const combinedWhere = {
        ...where,
        ...(fundId ? { fundId } : {}),
      };
      const payload = await requestJson(fetchImpl, {
        baseUrl: config.baseUrl,
        path: `${collectionsBase}/${encodeURIComponent(activeCollectionId)}/query`,
        method: "POST",
        body: {
          query_embeddings: [queryEmbedding],
          n_results: topK,
          where: combinedWhere,
          include: ["documents", "metadatas", "distances"],
        },
      });

      return normalizeQueryResult(payload);
    },
  };
}

function buildUpsertPayload(chunks) {
  return {
    ids: chunks.map((chunk) => chunk.chunkId),
    embeddings: chunks.map((chunk) => chunk.embedding),
    documents: chunks.map((chunk) => chunk.text),
    metadatas: chunks.map((chunk) => buildChromaMetadata(chunk)),
  };
}

function buildChromaMetadata(chunk) {
  const embeddingMetadata = chunk.embeddingMetadata || {};
  return stripNullish({
    chunkId: chunk.chunkId,
    fundId: chunk.fundId,
    fundName: chunk.fundName,
    sourceUrl: chunk.sourceUrl,
    sourceType: chunk.sourceType,
    status: chunk.status,
    fetchedAt: chunk.fetchedAt,
    parserVersion: chunk.parserVersion,
    chunkType: chunk.chunkType,
    chunkSubtype: chunk.chunkSubtype,
    fieldName: chunk.fieldName,
    sectionName: chunk.sectionName,
    sequenceNumber: chunk.sequenceNumber,
    textHash: chunk.textHash,
    embeddingModel: embeddingMetadata.embeddingModel,
    embeddingDimensions: embeddingMetadata.embeddingDimensions,
    normalized: embeddingMetadata.normalized,
    embeddedAt: embeddingMetadata.embeddedAt,
  });
}

async function requestJson(fetchImpl, options) {
  const url = new URL(options.path, ensureTrailingSlash(options.baseUrl));
  const response = await fetchImpl(url.toString(), {
    method: options.method,
    headers: {
      "content-type": "application/json",
    },
    ...(options.body ? { body: JSON.stringify(options.body) } : {}),
  });

  if (options.allowNotFound && response.status === 404) {
    return null;
  }

  if (!response.ok) {
    const body = await safeReadText(response);
    throw new ChromaStoreError(
      `Chroma request failed with HTTP ${response.status}${body ? `: ${body}` : ""}`
    );
  }

  if (response.status === 204) {
    return {};
  }

  return response.json();
}

function normalizeQueryResult(payload) {
  const ids = payload?.ids?.[0] || [];
  const documents = payload?.documents?.[0] || [];
  const metadatas = payload?.metadatas?.[0] || [];
  const distances = payload?.distances?.[0] || [];

  return ids.map((id, index) => ({
    id,
    chunkId: id,
    text: documents[index],
    metadata: metadatas[index] || {},
    distance: distances[index],
    score:
      typeof distances[index] === "number" ? 1 / (1 + distances[index]) : null,
  }));
}

function stripNullish(value) {
  return Object.fromEntries(
    Object.entries(value).filter(
      ([, entry]) => entry !== null && entry !== undefined
    )
  );
}

function ensureTrailingSlash(value) {
  return String(value).endsWith("/") ? value : `${value}/`;
}

async function safeReadText(response) {
  try {
    return await response.text();
  } catch {
    return "";
  }
}
