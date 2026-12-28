import test from "node:test";
import assert from "node:assert/strict";
import path from "node:path";
import { pathToFileURL } from "node:url";

const candidate = process.env.VOLATIAI_CANDIDATE;

if (!candidate) {
  throw new Error("VOLATIAI_CANDIDATE missing");
}

function createKV(options = {}) {
  const values = new Map();
  const stats = {
    reads: 0,
    writes: 0,
    deletes: 0,
  };

  return {
    stats,

    async get(key) {
      stats.reads++;
      if (options.failRead) throw new Error("MOCK_KV_READ_FAILURE");
      return values.get(key) ?? null;
    },

    async put(key, value) {
      stats.writes++;
      if (options.failWrite) throw new Error("MOCK_KV_WRITE_FAILURE");
      values.set(key, value);
    },

    async delete(key) {
      stats.deletes++;
      values.delete(key);
    },

    async list() {
      return {
        keys: [...values.keys()].map(name => ({ name })),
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
  test(`${name}: public root cannot write KV`, async () => {
    const kv = createKV();

    const response = await worker.fetch(
      req("/"),
      makeEnv(kv),
      {},
    );

    assert.ok(response instanceof Response);
    assert.equal(kv.stats.writes, 0);
    assert.equal(kv.stats.deletes, 0);
  });

  test(`${name}: invalid shard token rejected`, async () => {
    const kv = createKV();

    const response = await worker.fetch(
      req("/internal/run?shard=0", "POST", "wrong"),
      makeEnv(kv),
      {},
    );

    assert.equal(response.status, 401);
    assert.equal(kv.stats.writes, 0);
  });

  test(`${name}: missing shard token rejected`, async () => {
    const kv = createKV();

    const response = await worker.fetch(
      req("/internal/run?shard=0", "POST"),
      makeEnv(kv),
      {},
    );

    assert.equal(response.status, 401);
    assert.equal(kv.stats.writes, 0);
  });
}

test("slow: unauthorized publish-hash rejected", async () => {
  const kv = createKV();

  const response = await workers["sector-slow"].fetch(
    req("/publish-hash", "POST"),
    makeEnv(kv),
    {},
  );

  assert.equal(response.status, 401);
  assert.equal(kv.stats.writes, 0);
});

test("slow: authorized publish-hash writes KV", async () => {
  const kv = createKV();

  const request = new Request(
    "https://example.test/publish-hash",
    {
      method: "POST",
      headers: {
        Authorization: "Bearer test-secret",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        hash: "0123456789abcdef",
      }),
    },
  );

  const response = await workers["sector-slow"].fetch(
    request,
    makeEnv(kv),
    {},
  );

  assert.equal(response.status, 200);
  assert.equal(kv.stats.writes, 1);
});

test("slow: public sweep rejected", async () => {
  const kv = createKV();

  const response = await workers["sector-slow"].fetch(
    req("/_sweep"),
    makeEnv(kv),
    {},
  );

  assert.notEqual(response.status, 200);
  assert.equal(kv.stats.writes, 0);
});

test("slow: unauthorized snapshot rejected", async () => {
  const kv = createKV();

  const response = await workers["sector-slow"].fetch(
    req("/_correlation?snapshot=1"),
    makeEnv(kv),
    {},
  );

  assert.equal(response.status, 401);
  assert.equal(kv.stats.writes, 0);
});
