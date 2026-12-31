import { pathToFileURL } from "node:url";

export class RuntimeMeter {
  constructor() {
    this.metrics = {
      invocations: 0,
      kv_reads: 0,
      kv_writes: 0,
      external_requests: 0,
      cache_hits: 0,
      cache_misses: 0
    };

    this.fetchKeys = new Set();
    this.duplicate_requests = 0;
  }

  snapshot() {
    return {
      ...this.metrics,
      duplicate_requests: this.duplicate_requests
    };
  }
}

export function createMockKV(
  meter,
  { readonly = true } = {}
) {
  const store = new Map();

  return {
    async get(key) {
      meter.metrics.kv_reads++;
      return store.get(key) ?? null;
    },

    async getWithMetadata(key) {
      meter.metrics.kv_reads++;

      return {
        value: store.get(key) ?? null,
        metadata: null
      };
    },

    async list() {
      meter.metrics.kv_reads++;

      return {
        keys: [...store.keys()].map(
          name => ({ name })
        ),
        list_complete: true
      };
    },

    async put(key, value) {
      meter.metrics.kv_writes++;

      if (readonly) {
        throw new Error(
          "READ_ONLY_KV_MUTATION_BLOCKED"
        );
      }

      store.set(key, value);
    },

    async delete(key) {
      meter.metrics.kv_writes++;

      if (readonly) {
        throw new Error(
          "READ_ONLY_KV_MUTATION_BLOCKED"
        );
      }

      store.delete(key);
    }
  };
}

export function createMockFetch(meter) {
  return async function mockedFetch(input, init = {}) {
    const request = new Request(input, init);

    meter.metrics.external_requests++;

    const key = [
      request.method,
      request.url
    ].join(":");

    if (meter.fetchKeys.has(key)) {
      meter.duplicate_requests++;
    }

    meter.fetchKeys.add(key);

    throw new Error(
      "NETWORK_ISOLATION_BLOCKED"
    );
  };
}

export async function executeWorker({
  workerPath,
  url,
  readonly = true,
  environment = {}
}) {
  const meter = new RuntimeMeter();

  const moduleURL =
    pathToFileURL(workerPath).href;

  const workerModule =
    await import(moduleURL);

  const worker =
    workerModule.default;

  if (!worker ||
      typeof worker.fetch !== "function") {
    throw new Error(
      "WORKER_FETCH_EXPORT_MISSING"
    );
  }

  const kv = createMockKV(
    meter,
    { readonly }
  );

  const env = {
    ...environment,
    SECTOR_KV: kv
  };

  const originalFetch = globalThis.fetch;

  globalThis.fetch =
    createMockFetch(meter);

  try {
    meter.metrics.invocations++;

    const response = await worker.fetch(
      new Request(url),
      env,
      {
        waitUntil() {},
        passThroughOnException() {}
      }
    );

    if (!(response instanceof Response)) {
      throw new Error(
        "INVALID_WORKER_RESPONSE"
      );
    }

    return {
      status: response.status,
      metrics: meter.snapshot()
    };
  } finally {
    globalThis.fetch = originalFetch;
  }
}
