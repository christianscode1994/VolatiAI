import test from "node:test";
import assert from "node:assert/strict";

import {
  EfficiencyMeter,
  instrumentKV,
  instrumentFetch
} from "../resource_efficiency/engine_v2.mjs";

test("read-only KV rejects writes", async () => {
  let actualWrites = 0;

  const kv = {
    async get() {
      return "value";
    },

    async put() {
      actualWrites++;
    },

    async delete() {
      actualWrites++;
    }
  };

  const meter = new EfficiencyMeter();

  const wrapped = instrumentKV(
    kv,
    meter,
    "example"
  );

  await wrapped.get("key");

  await assert.rejects(
    wrapped.put("key", "value"),
    /READ_ONLY/
  );

  assert.equal(actualWrites, 0);

  const metrics =
    meter.snapshot().sectors.example;

  assert.equal(
    metrics.kv_reads_successful,
    1
  );

  assert.equal(
    metrics.kv_writes_attempted,
    1
  );

  assert.equal(
    metrics.kv_writes_successful,
    0
  );
});

test("concurrent GET requests deduplicate", async () => {
  let calls = 0;

  const fetcher = async () => {
    calls++;

    return new Response("ok");
  };

  const meter = new EfficiencyMeter();

  const wrapped = instrumentFetch(
    fetcher,
    meter,
    "example"
  );

  const [a, b] = await Promise.all([
    wrapped("https://example.com/data"),
    wrapped("https://example.com/data")
  ]);

  assert.equal(await a.text(), "ok");
  assert.equal(await b.text(), "ok");
  assert.equal(calls, 1);

  const metrics =
    meter.snapshot().sectors.example;

  assert.equal(
    metrics.external_requests_actual,
    1
  );

  assert.equal(
    metrics.duplicate_requests,
    1
  );
});

test("authorization contexts remain isolated", async () => {
  let calls = 0;

  const fetcher = async () => {
    calls++;
    return new Response("ok");
  };

  const meter = new EfficiencyMeter();

  const wrapped = instrumentFetch(
    fetcher,
    meter,
    "example"
  );

  await Promise.all([
    wrapped("https://example.com/data", {
      headers: {
        authorization: "Bearer A"
      }
    }),

    wrapped("https://example.com/data", {
      headers: {
        authorization: "Bearer B"
      }
    })
  ]);

  assert.equal(calls, 2);
});
