import test from "node:test";
import assert from "node:assert/strict";

test("unexpected network requests are rejected", async () => {
  const previous = globalThis.fetch;
  const unexpected = [];

  globalThis.fetch = async input => {
    const url = String(input?.url || input);
    unexpected.push(url);
    throw new Error("UNEXPECTED_NETWORK_REQUEST");
  };

  try {
    await assert.rejects(
      globalThis.fetch("https://unexpected.example"),
      /UNEXPECTED_NETWORK_REQUEST/,
    );

    assert.equal(unexpected.length, 1);
  } finally {
    globalThis.fetch = previous;
  }
});
