import { test } from "node:test";
import assert from "node:assert/strict";
import {
  withTimeout,
  CircuitBreaker,
  RetryBudget,
  WriteRateLimiter,
} from "../workers/_shared/fetch_hardening.mjs";

test("withTimeout: fast resolves", async () => {
  const result = await withTimeout(async () => "ok", 1000);
  assert.equal(result.ok, true);
  assert.equal(result.response, "ok");
});

test("withTimeout: slow times out", async () => {
  const slow = (signal) => new Promise((_, reject) => {
    signal.addEventListener("abort", () => {
      const e = new Error("aborted"); e.name = "AbortError"; reject(e);
    });
    setTimeout(() => {}, 5000);
  });
  const result = await withTimeout(slow, 50);
  assert.equal(result.ok, false);
  assert.equal(result.reason, "timeout");
});

test("withTimeout: non-abort propagates", async () => {
  await assert.rejects(() => withTimeout(async () => { throw new Error("net"); }, 1000), /net/);
});

test("CircuitBreaker: trips after threshold", () => {
  const cb = new CircuitBreaker({ threshold: 3 });
  assert.equal(cb.isOpen("a"), false);
  cb.recordFailure("a"); cb.recordFailure("a");
  assert.equal(cb.isOpen("a"), false);
  cb.recordFailure("a");
  assert.equal(cb.isOpen("a"), true);
});

test("CircuitBreaker: success resets", () => {
  const cb = new CircuitBreaker({ threshold: 2 });
  cb.recordFailure("a"); cb.recordSuccess("a"); cb.recordFailure("a");
  assert.equal(cb.isOpen("a"), false);
});

test("CircuitBreaker: per-source isolation", () => {
  const cb = new CircuitBreaker({ threshold: 2 });
  cb.recordFailure("a"); cb.recordFailure("a");
  assert.equal(cb.isOpen("a"), true);
  assert.equal(cb.isOpen("b"), false);
});

test("RetryBudget: caps per-source", () => {
  const rb = new RetryBudget({ maxPerSource: 3 });
  rb.consume("a"); rb.consume("a"); rb.consume("a");
  assert.equal(rb.canRetry("a"), false);
});

test("RetryBudget: per-source isolation", () => {
  const rb = new RetryBudget({ maxPerSource: 1 });
  rb.consume("a");
  assert.equal(rb.canRetry("a"), false);
  assert.equal(rb.canRetry("b"), true);
});

function mockKV() {
  const store = new Map();
  return {
    async get(k) { return store.get(k) ?? null; },
    async put(k, v) { store.set(k, v); },
    _store: store,
  };
}

test("WriteRateLimiter: first write allowed", async () => {
  const lim = new WriteRateLimiter({ KV: mockKV() }, { cooldownMs: 1000 });
  const r = await lim.canWrite("btc");
  assert.equal(r.allowed, true);
  assert.equal(r.reason, "first");
});

test("WriteRateLimiter: blocked within cooldown", async () => {
  const lim = new WriteRateLimiter({ KV: mockKV() }, { cooldownMs: 60000 });
  await lim.recordWrite("btc");
  const r = await lim.canWrite("btc");
  assert.equal(r.allowed, false);
  assert.equal(r.reason, "cooldown");
  assert.ok(r.remaining_ms > 0);
});

test("WriteRateLimiter: force overrides", async () => {
  const lim = new WriteRateLimiter({ KV: mockKV() }, { cooldownMs: 60000 });
  await lim.recordWrite("btc");
  const r = await lim.canWrite("btc", { force: true });
  assert.equal(r.allowed, true);
});

test("WriteRateLimiter: elapsed allows write", async () => {
  const lim = new WriteRateLimiter({ KV: mockKV() }, { cooldownMs: 10 });
  await lim.recordWrite("btc");
  await new Promise(r => setTimeout(r, 20));
  const r = await lim.canWrite("btc");
  assert.equal(r.allowed, true);
  assert.equal(r.reason, "cooldown_elapsed");
});

test("WriteRateLimiter: stats tracked", async () => {
  const lim = new WriteRateLimiter({ KV: mockKV() }, { cooldownMs: 60000 });
  await lim.recordWrite("btc");
  lim.recordSkip(); lim.recordSkip();
  const s = lim.statsSnapshot();
  assert.equal(s.allowed, 1);
  assert.equal(s.skipped, 2);
});
