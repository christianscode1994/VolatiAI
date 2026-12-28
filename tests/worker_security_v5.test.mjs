import test from "node:test";
import assert from "node:assert/strict";
import path from "node:path";
import { pathToFileURL } from "node:url";

const candidate = process.env.VOLATIAI_CANDIDATE;

if (!candidate) {
  throw new Error("VOLATIAI_CANDIDATE missing");
}

const originalFetch = globalThis.fetch;

function installNetworkIsolation() {
  globalThis.fetch = async (input) => {
    const url = String(input?.url || input);

    throw new Error(
      `UNEXPECTED_EXTERNAL_NETWORK_REQUEST: ${url}`
    );
  };
}

installNetworkIsolation();

function mockKV(options = {}) {
  const store = new Map();
  const stats = {
    reads: 0,
    attemptedWrites: 0,
    successfulWrites: 0,
    attemptedDeletes: 0,
  };

  return {
    stats,

    async get(key) {
      stats.reads++;
      if (options.failRead) {
        throw new Error("MOCK_KV_READ_FAILURE");
      }
      return store.get(key) ?? null;
    },

    async put(key, value) {
      stats.attemptedWrites++;

      if (options.failWrite) {
        throw new Error("MOCK_KV_WRITE_FAILURE");
      }

      store.set(key, value);
      stats.successfulWrites++;
    },

    async delete(key) {
      stats.attemptedDeletes++;
      store.delete(key);
    },

    async list() {
      return {
        keys: [...store.keys()].map(name => ({ name })),
      };
    },
  };
}

function makeEnv(kv) {
  return {
    SECTOR_KV: kv,
    RUN_TOKEN: "test-secret",
  };
}

function req(pathname, method = "GET", token = null) {
  return new Request(`https://example.test${pathname}`, {
    method,
    headers: token
      ? { Authorization: `Bearer ${token}` }
      : {},
  });
}

const workers = {};

for (const name of ["sector-slow", "sector-dense"]) {
  const file = path.join(
    candidate,
    "workers",
    name,
    "src",
    "index.js",
  );

  workers[name] = (
    await import(pathToFileURL(file).href)
  ).default;
}

for (const [name, worker] of Object.entries(workers)) {
  test(`${name}: public root has zero mutations`, async () => {
    const kv = mockKV();

    const response = await worker.fetch(
      req("/"),
      makeEnv(kv),
      {},
    );

    assert.ok(response instanceof Response);
    assert.equal(kv.stats.attemptedWrites, 0);
    assert.equal(kv.stats.attemptedDeletes, 0);
  });

  test(`${name}: unauthorized shard rejected`, async () => {
    const kv = mockKV();

    const response = await worker.fetch(
      req("/internal/run?shard=0", "POST"),
      makeEnv(kv),
      {},
    );

    assert.equal(response.status, 401);
    assert.equal(kv.stats.attemptedWrites, 0);
  });
}

test("slow: unauthorized snapshot rejected", async () => {
  const kv = mockKV();

  const response = await workers["sector-slow"].fetch(
    req("/_correlation?snapshot=1"),
    makeEnv(kv),
    {},
  );

  assert.equal(response.status, 401);
  assert.equal(kv.stats.attemptedWrites, 0);
});

test("slow: authorized publish-hash writes", async () => {
  const kv = mockKV();

  const response = await workers["sector-slow"].fetch(
    new Request("https://example.test/publish-hash", {
      method: "POST",
      headers: {
        Authorization: "Bearer test-secret",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        hash: "0123456789abcdef",
      }),
    }),
    makeEnv(kv),
    {},
  );

  assert.equal(response.status, 200);
  assert.equal(kv.stats.successfulWrites, 1);
});

test("slow: KV write failure reports failure", async () => {
  const kv = mockKV({ failWrite: true });

  const response = await workers["sector-slow"].fetch(
    new Request("https://example.test/publish-hash", {
      method: "POST",
      headers: {
        Authorization: "Bearer test-secret",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        hash: "0123456789abcdef",
      }),
    }),
    makeEnv(kv),
    {},
  );

  assert.equal(response.status, 500);
  assert.equal(kv.stats.attemptedWrites, 1);
  assert.equal(kv.stats.successfulWrites, 0);
});

test("network isolation rejects unknown URLs", async () => {
  await assert.rejects(
    globalThis.fetch("https://unknown.example/api"),
    /UNEXPECTED_EXTERNAL_NETWORK_REQUEST/,
  );
});

test.after(() => {
  globalThis.fetch = originalFetch;
});
