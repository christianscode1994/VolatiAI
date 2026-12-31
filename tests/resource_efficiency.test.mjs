import test from "node:test";
import assert from "node:assert/strict";

import {
  ResourceMeter,
  readonlyKV,
  deduplicatedFetch
} from "../resource_efficiency/engine.mjs";

test("public KV cannot mutate", async () => {
  let writes = 0;

  const kv = {
    async get() {
      return "value";
    },
    async put() {
      writes++;
    },
    async delete() {
      writes++;
    }
  };

  const meter = new ResourceMeter();

  const readonly = readonlyKV(
    kv,
    meter,
    "example"
  );

  assert.equal(
    await readonly.get("key"),
    "value"
  );

  await assert.rejects(
    readonly.put("key", "value"),
    /READ_ONLY/
  );

  await assert.rejects(
    readonly.delete("key"),
    /READ_ONLY/
  );

  assert.equal(writes, 0);

  assert.equal(
    meter.snapshot().example.kv_reads,
    1
  );
});

test("duplicate GET requests share fetch", async () => {
  let actualFetches = 0;

  const meter = new ResourceMeter();

  const fetcher = async () => {
    actualFetches++;

    return new Response("ok", {
      status: 200
    });
  };

  const fetchOnce = deduplicatedFetch(
    fetcher,
    meter,
    "example"
  );

  const [a, b] = await Promise.all([
    fetchOnce("https://example.com/data"),
    fetchOnce("https://example.com/data")
  ]);

  assert.equal(await a.text(), "ok");
  assert.equal(await b.text(), "ok");

  assert.equal(actualFetches, 1);

  const metrics = meter.snapshot().example;

  assert.equal(metrics.external_requests, 2);
  assert.equal(metrics.duplicate_requests, 1);
});

test("freshness is deterministic", () => {
  const meter = new ResourceMeter();

  meter.collection(
    "example",
    "2026-12-29T10:00:00Z"
  );

  const snapshot = meter.snapshot(
    "2026-12-29T12:00:00Z"
  );

  assert.equal(
    snapshot.example.freshness_hours,
    2
  );
});

test("negative resource measurements rejected", () => {
  const meter = new ResourceMeter();

  assert.throws(
    () => meter.record("example", "kv_reads", -1)
  );
});
