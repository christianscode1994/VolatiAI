import test from "node:test";
import assert from "node:assert/strict";

import {
  RuntimeMeter,
  createMockKV,
  createMockFetch
} from "../resource_efficiency/runtime_v3.mjs";

test("read-only KV rejects mutations", async () => {
  const meter = new RuntimeMeter();

  const kv = createMockKV(
    meter,
    { readonly: true }
  );

  await assert.rejects(
    kv.put("key", "value"),
    /READ_ONLY/
  );

  assert.equal(
    meter.metrics.kv_writes,
    1
  );
});

test("KV reads are counted", async () => {
  const meter = new RuntimeMeter();

  const kv = createMockKV(meter);

  await kv.get("missing");

  assert.equal(
    meter.metrics.kv_reads,
    1
  );
});

test("external network is blocked", async () => {
  const meter = new RuntimeMeter();

  const fetcher =
    createMockFetch(meter);

  await assert.rejects(
    fetcher("https://example.com"),
    /NETWORK_ISOLATION_BLOCKED/
  );

  assert.equal(
    meter.metrics.external_requests,
    1
  );
});

test("duplicate requests are counted", async () => {
  const meter = new RuntimeMeter();

  const fetcher =
    createMockFetch(meter);

  for (let i = 0; i < 2; i++) {
    await assert.rejects(
      fetcher("https://example.com")
    );
  }

  assert.equal(
    meter.duplicate_requests,
    1
  );
});
