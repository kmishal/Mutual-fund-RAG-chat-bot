export class SourceApprovalError extends Error {
  constructor(sourceUrl) {
    super(`Source URL is not in the approved registry: ${sourceUrl}`);
    this.name = "SourceApprovalError";
    this.sourceUrl = sourceUrl;
  }
}

export function createApprovedSourceSet(funds) {
  return new Set(funds.map((fund) => fund.sourceUrl));
}

export async function fetchApprovedSource(sourceUrl, options = {}) {
  const {
    approvedSourceUrls,
    fetchImpl = globalThis.fetch,
    retries = 1,
    timeoutMs = 15000,
    now = () => new Date(),
  } = options;

  if (!approvedSourceUrls?.has(sourceUrl)) {
    throw new SourceApprovalError(sourceUrl);
  }

  let lastError = null;
  const attempts = Math.max(1, retries + 1);

  for (let attempt = 1; attempt <= attempts; attempt += 1) {
    const fetchedAt = now().toISOString();

    try {
      const response = await fetchWithTimeout(fetchImpl, sourceUrl, timeoutMs);
      const status = response.status;

      if (!response.ok) {
        lastError = `HTTP ${status}`;
        if (attempt < attempts && shouldRetryStatus(status)) {
          continue;
        }

        return {
          ok: false,
          sourceUrl,
          status,
          fetchedAt,
          html: null,
          error: lastError,
        };
      }

      return {
        ok: true,
        sourceUrl,
        status,
        fetchedAt,
        html: await response.text(),
        error: null,
      };
    } catch (error) {
      lastError = error instanceof Error ? error.message : String(error);

      if (attempt < attempts) {
        continue;
      }

      return {
        ok: false,
        sourceUrl,
        status: null,
        fetchedAt,
        html: null,
        error: lastError,
      };
    }
  }

  return {
    ok: false,
    sourceUrl,
    status: null,
    fetchedAt: now().toISOString(),
    html: null,
    error: lastError || "Unknown fetch failure",
  };
}

export async function fetchFundSource(fund, options = {}) {
  return fetchApprovedSource(fund.sourceUrl, options);
}

function shouldRetryStatus(status) {
  return status === 408 || status === 429 || status >= 500;
}

async function fetchWithTimeout(fetchImpl, sourceUrl, timeoutMs) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), timeoutMs);

  try {
    return await fetchImpl(sourceUrl, {
      signal: controller.signal,
      redirect: "follow",
      headers: {
        "user-agent":
          "mutual-funds-rag-chatbot/0.1 (+https://groww.in/mutual-funds)",
      },
    });
  } finally {
    clearTimeout(timeout);
  }
}
