import test from "node:test";
import assert from "node:assert/strict";

import {
  RuntimeMeter,
  createMockKV,
  createMockFetch
} from "../resource_efficiency/runtime_v3.mjs";

test("blocked writes remain observable", async () => {
  const meter = new RuntimeMeter();
  const kv = createMockKV(meter, {
    readonly: true
  });

  await assert.rejects(
    kv.put("forbidden", "value"),
    /READ_ONLY/
  );

  assert.equal(
    meter.metrics.kv_writes,
    1
  );
});

test("unexpected network attempts are rejected", async () => {
  const meter = new RuntimeMeter();
  const fetcher = createMockFetch(meter);

  await assert.rejects(
    fetcher("https://unexpected.example"),
    /NETWORK_ISOLATION_BLOCKED/
  );

  assert.equal(
    meter.metrics.external_requests,
    1
  );
});
