import { createHash } from "node:crypto";

const METRICS = [
  "invocations",
  "cpu_ms",
  "kv_reads_attempted",
  "kv_reads_successful",
  "kv_writes_attempted",
  "kv_writes_successful",
  "external_requests_logical",
  "external_requests_actual",
  "external_requests_failed",
  "duplicate_requests",
  "cache_hits",
  "cache_misses"
];

export class EfficiencyMeter {
  constructor() {
    this.sectors = new Map();
  }

  sector(name) {
    if (!this.sectors.has(name)) {
      this.sectors.set(
        name,
        Object.fromEntries(
          METRICS.map(metric => [metric, 0])
        )
      );
    }

    return this.sectors.get(name);
  }

  record(sector, metric, amount = 1) {
    if (!METRICS.includes(metric)) {
      throw new Error(`Unknown metric: ${metric}`);
    }

    if (!Number.isFinite(amount) || amount < 0) {
      throw new Error("Invalid measurement");
    }

    this.sector(sector)[metric] += amount;
  }

  snapshot() {
    return {
      version: 2,
      sectors: Object.fromEntries(
        [...this.sectors.entries()].sort(
          ([a], [b]) => a.localeCompare(b)
        )
      )
    };
  }
}

export function instrumentKV(
  kv,
  meter,
  sector,
  { readonly = true } = {}
) {
  return new Proxy(kv, {
    get(target, property) {
      if (property === "get" ||
          property === "list") {
        return async (...args) => {
          meter.record(
            sector,
            "kv_reads_attempted"
          );

          const result =
            await target[property](...args);

          meter.record(
            sector,
            "kv_reads_successful"
          );

          return result;
        };
      }

      if (property === "put" ||
          property === "delete") {
        return async (...args) => {
          meter.record(
            sector,
            "kv_writes_attempted"
          );

          if (readonly) {
            throw new Error(
              "READ_ONLY_KV_MUTATION_BLOCKED"
            );
          }

          const result =
            await target[property](...args);

          meter.record(
            sector,
            "kv_writes_successful"
          );

          return result;
        };
      }

      const value =
        Reflect.get(target, property, target);

      return typeof value === "function"
        ? value.bind(target)
        : value;
    }
  });
}

function fingerprint(url, options = {}) {
  const parsed = new URL(url);

  parsed.hash = "";
  parsed.searchParams.sort();

  const headers = new Headers(options.headers);

  const selectedHeaders = [
    "accept",
    "authorization",
    "cookie",
    "user-agent"
  ];

  const identity = selectedHeaders.map(
    name => [
      name,
      headers.get(name) || ""
    ]
  );

  return createHash("sha256")
    .update(
      JSON.stringify({
        method: "GET",
        url: parsed.toString(),
        headers: identity
      })
    )
    .digest("hex");
}

export function instrumentFetch(
  fetchImpl,
  meter,
  sector
) {
  const pending = new Map();

  return async (url, options = {}) => {
    const method =
      (options.method || "GET").toUpperCase();

    meter.record(
      sector,
      "external_requests_logical"
    );

    if (method !== "GET") {
      meter.record(
        sector,
        "external_requests_actual"
      );

      try {
        return await fetchImpl(url, options);
      } catch (error) {
        meter.record(
          sector,
          "external_requests_failed"
        );

        throw error;
      }
    }

    const key = fingerprint(url, options);

    if (pending.has(key)) {
      meter.record(
        sector,
        "duplicate_requests"
      );

      const response = await pending.get(key);
      return response.clone();
    }

    meter.record(
      sector,
      "external_requests_actual"
    );

    const promise = Promise.resolve()
      .then(() => fetchImpl(url, options));

    pending.set(key, promise);

    try {
      const response = await promise;
      return response.clone();
    } catch (error) {
      meter.record(
        sector,
        "external_requests_failed"
      );

      throw error;
    } finally {
      pending.delete(key);
    }
  };
}
