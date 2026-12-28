import test from "node:test";
import assert from "node:assert/strict";
import path from "node:path";
import { pathToFileURL } from "node:url";

const candidate = process.env.VOLATIAI_CANDIDATE;

if (!candidate) {
  throw new Error("VOLATIAI_CANDIDATE missing");
}

function createKV() {
  const store = new Map();
  const stats = {
    attemptedWrites: 0,
    successfulWrites: 0,
    deletes: 0,
  };

  return {
    stats,

    async get(key) {
      return store.get(key) ?? null;
    },

    async put(key, value) {
      stats.attemptedWrites++;
      store.set(key, value);
      stats.successfulWrites++;
    },

    async delete(key) {
      stats.deletes++;
      store.delete(key);
    },

    async list() {
      return {
        keys: [...store.keys()].map(name => ({ name })),
      };
    },
  };
}

const unexpectedNetwork = [];
const originalFetch = globalThis.fetch;

globalThis.fetch = async input => {
  const url = String(input?.url || input);
  unexpectedNetwork.push(url);
  throw new Error("UNEXPECTED_NETWORK_REQUEST");
};

const workers = {};

for (const name of ["sector-slow", "sector-dense"]) {
  const file = path.join(
    candidate,
    "workers",
    name,
    "src/index.js",
  );

  workers[name] = (
    await import(pathToFileURL(file).href)
  ).default;
}

for (const [name, worker] of Object.entries(workers)) {
  test(`${name}: public root remains read-only`, async () => {
    const kv = createKV();

    const response = await worker.fetch(
      new Request("https://example.test/"),
      {
        RUN_TOKEN: "secret",
        SECTOR_KV: kv,
      },
      {},
    );

    assert.ok(response instanceof Response);
    assert.equal(kv.stats.attemptedWrites, 0);
    assert.equal(kv.stats.deletes, 0);
  });

  test(`${name}: invalid shard cannot write`, async () => {
    const kv = createKV();

    const response = await worker.fetch(
      new Request("https://example.test/internal/run?shard=0", {
        method: "POST",
        headers: {
          Authorization: "Bearer invalid",
        },
      }),
      {
        RUN_TOKEN: "secret",
        SECTOR_KV: kv,
      },
      {},
    );

    assert.equal(response.status, 401);
    assert.equal(kv.stats.attemptedWrites, 0);
  });
}

test("unexpected network attempts remain zero", () => {
  assert.deepEqual(unexpectedNetwork, []);
});

test.after(() => {
  globalThis.fetch = originalFetch;
});
