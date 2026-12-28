import test from "node:test";
import assert from "node:assert/strict";

import {
  authorized,
  classifyRequest,
  readonlyKV,
} from "../scripts/volatiai_hardening_policy.mjs";

const env = { RUN_TOKEN: "test-secret" };

function request(path, method = "GET", token = null) {
  const headers = token
    ? { Authorization: `Bearer ${token}` }
    : {};

  return new Request(`https://example.test${path}`, {
    method,
    headers,
  });
}

test("public requests are not authorized", () => {
  assert.equal(authorized(request("/btc/signal"), env), false);
});

test("valid bearer token authenticates", () => {
  assert.equal(
    authorized(request("/internal/run", "POST", "test-secret"), env),
    true,
  );
});

test("wrong token is rejected", () => {
  assert.equal(
    authorized(request("/internal/run", "POST", "wrong"), env),
    false,
  );
});

test("public signals never require writable KV", () => {
  const result = classifyRequest(
    request("/btc/signal"),
    env,
    "slow",
  );

  assert.equal(result.needsWrite, false);
});

test("authorized shard execution is privileged", () => {
  const result = classifyRequest(
    request("/internal/run?shard=0", "POST", "test-secret"),
    env,
    "slow",
  );

  assert.equal(result.privileged, true);
  assert.equal(result.needsWrite, true);
  assert.equal(result.authorized, true);
});

test("snapshot requires explicit route", () => {
  const result = classifyRequest(
    request("/_correlation?snapshot=1", "GET", "test-secret"),
    env,
    "slow",
  );

  assert.equal(result.snapshot, true);
  assert.equal(result.needsWrite, true);
});

test("ordinary correlation reads do not need writes", () => {
  const result = classifyRequest(
    request("/_correlation?days=1"),
    env,
    "slow",
  );

  assert.equal(result.needsWrite, false);
});

test("readonly KV rejects put and delete", async () => {
  let mutations = 0;

  const kv = {
    async get() { return "value"; },
    async put() { mutations++; },
    async delete() { mutations++; },
  };

  const readonly = readonlyKV(kv);

  assert.equal(await readonly.get("key"), "value");

  await assert.rejects(
    readonly.put("key", "value"),
    /READ_ONLY_KV_MUTATION_BLOCKED/,
  );

  await assert.rejects(
    readonly.delete("key"),
    /READ_ONLY_KV_MUTATION_BLOCKED/,
  );

  assert.equal(mutations, 0);
});
