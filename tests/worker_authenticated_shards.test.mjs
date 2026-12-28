import test from "node:test";
import assert from "node:assert/strict";
import path from "node:path";
import { pathToFileURL } from "node:url";

const root = (process.env.VOLATIAI_CANDIDATE || process.env.VOLATIAI_BASELINE || process.cwd());

if (!root) throw new Error("VOLATIAI_CANDIDATE or VOLATIAI_BASELINE missing; repo root has no workers");

function makeKV() {
  const store = new Map();
  const stats = { writes: 0 };

  return {
    stats,

    async get(key) {
      return store.get(key) ?? null;
    },

    async put(key, value) {
      stats.writes++;
      store.set(key, value);
    },

    async delete(key) {
      store.delete(key);
    },
  };
}

for (const name of ["sector-slow", "sector-dense"]) {
  const file = path.join(root, "workers", name, "src/index.js");
  const worker = (await import(pathToFileURL(file).href)).default;

  test(`${name}: invalid token rejected`, async () => {
    const kv = makeKV();

    const response = await worker.fetch(
      new Request("https://example.test/internal/run?shard=0", {
        method: "POST",
        headers: { Authorization: "Bearer invalid" },
      }),
      {
        RUN_TOKEN: "secret",
        SECTOR_KV: kv,
      },
      {},
    );

    assert.equal(response.status, 401);
    assert.equal(kv.stats.writes, 0);
  });

  test(`${name}: authorized shard route is recognized`, async () => {
    // This test intentionally does not invoke the full cron fleet.
    // It verifies route classification only.
    const policyFile = path.join(
      root,
      "workers/shared/security-policy.mjs",
    );

    const policy = await import(pathToFileURL(policyFile).href);

    const request = new Request(
      "https://example.test/internal/run?shard=0",
      {
        method: "POST",
        headers: { Authorization: "Bearer secret" },
      },
    );

    const result = policy.classifyRequest(
      request,
      { RUN_TOKEN: "secret" },
      name === "sector-slow" ? "slow" : "dense",
    );

    assert.equal(result.canWrite, true);
  });
}
