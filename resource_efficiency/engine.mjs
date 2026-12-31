import { createHash } from "node:crypto";

export class ResourceMeter {
  constructor() {
    this.sectors = new Map();
    this.requests = new Set();
  }

  sector(name) {
    if (!this.sectors.has(name)) {
      this.sectors.set(name, {
        invocations: 0,
        cpu_ms: 0,
        kv_reads: 0,
        kv_writes: 0,
        external_requests: 0,
        duplicate_requests: 0,
        cache_hits: 0,
        cache_misses: 0,
        latest_collection: null
      });
    }

    return this.sectors.get(name);
  }

  record(name, metric, amount = 1) {
    const sector = this.sector(name);

    if (!(metric in sector) ||
        metric === "latest_collection") {
      throw new Error(`Unknown metric: ${metric}`);
    }

    if (!Number.isFinite(amount) || amount < 0) {
      throw new Error("Invalid resource amount");
    }

    sector[metric] += amount;
  }

  collection(name, timestamp) {
    const parsed = Date.parse(timestamp);

    if (!Number.isFinite(parsed)) {
      throw new Error("Invalid collection timestamp");
    }

    const sector = this.sector(name);
    const previous = sector.latest_collection;

    if (!previous || parsed > Date.parse(previous)) {
      sector.latest_collection =
        new Date(parsed).toISOString();
    }
  }

  request(name, method, url) {
    const normalized = new URL(url);
    normalized.hash = "";

    normalized.searchParams.sort();

    const identity = createHash("sha256")
      .update(
        JSON.stringify([
          name,
          method.toUpperCase(),
          normalized.toString()
        ])
      )
      .digest("hex");

    this.record(name, "external_requests");

    if (this.requests.has(identity)) {
      this.record(name, "duplicate_requests");
      return false;
    }

    this.requests.add(identity);
    return true;
  }

  snapshot(now = new Date().toISOString()) {
    const current = Date.parse(now);

    if (!Number.isFinite(current)) {
      throw new Error("Invalid snapshot timestamp");
    }

    const result = {};

    for (const [name, metrics] of this.sectors) {
      const cacheTotal =
        metrics.cache_hits + metrics.cache_misses;

      result[name] = {
        ...metrics,

        cache_hit_rate:
          cacheTotal === 0
            ? null
            : metrics.cache_hits / cacheTotal,

        freshness_hours:
          metrics.latest_collection === null
            ? null
            : Math.max(
                0,
                (current -
                  Date.parse(metrics.latest_collection)) /
                  3600000
              )
      };
    }

    return Object.fromEntries(
      Object.entries(result).sort(
        ([a], [b]) => a.localeCompare(b)
      )
    );
  }
}

export function readonlyKV(kv, meter, sector) {
  return new Proxy(kv, {
    get(target, property) {
      if (
        property === "put" ||
        property === "delete"
      ) {
        return async () => {
          throw new Error(
            "READ_ONLY_KV_MUTATION_BLOCKED"
          );
        };
      }

      if (property === "get") {
        return async (...args) => {
          meter.record(sector, "kv_reads");
          return target.get(...args);
        };
      }

      if (property === "list") {
        return async (...args) => {
          meter.record(sector, "kv_reads");
          return target.list(...args);
        };
      }

      const value = Reflect.get(target, property, target);

      return typeof value === "function"
        ? value.bind(target)
        : value;
    }
  });
}

export function deduplicatedFetch(
  fetchImpl,
  meter,
  sector
) {
  const pending = new Map();

  return async (url, options = {}) => {
    const method = (options.method || "GET")
      .toUpperCase();

    if (method !== "GET") {
      throw new Error(
        "Only GET requests support deduplication"
      );
    }

    const parsed = new URL(url);
    parsed.hash = "";
    parsed.searchParams.sort();

    const key = parsed.toString();

    meter.request(sector, method, key);

    if (!pending.has(key)) {
      const promise = Promise.resolve()
        .then(() => fetchImpl(url, options))
        .then(async response => {
          if (!response.ok) {
            throw new Error(
              `Upstream HTTP ${response.status}`
            );
          }

          return response;
        });

      pending.set(key, promise);

      promise.catch(() => {
        if (pending.get(key) === promise) {
          pending.delete(key);
        }
      });
    }

    const response = await pending.get(key);

    return response.clone();
  };
}
