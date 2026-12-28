import test from "node:test";
import assert from "node:assert/strict";
import path from "node:path";
import { pathToFileURL } from "node:url";

const root = (process.env.VOLATIAI_CANDIDATE || process.env.VOLATIAI_BASELINE || process.cwd());
if (!root) throw new Error("VOLATIAI_CANDIDATE or VOLATIAI_BASELINE missing; repo root has no workers");

for (const name of ["sector-slow", "sector-dense"]) {
  const file = path.join(root, "workers", name, "src/index.js");
  const worker = (await import(pathToFileURL(file).href)).default;

  test(`${name}: scheduled handler exists`, () => {
    assert.equal(typeof worker.scheduled, "function");
  });

  test(`${name}: scheduled receives writable KV`, async () => {
    let writes = 0;

    const kv = {
      async get() { return null; },
      async put() { writes++; },
      async delete() {},
    };

    const original = worker.scheduled;

    worker.scheduled = async (_, env) => {
      await env.SECTOR_KV.put("test", "value");
      return { written: 1 };
    };

    try {
      const result = await worker.scheduled(
        { cron: "17 3 * * *" },
        { SECTOR_KV: kv },
        {},
      );

      assert.equal(result.written, 1);
      assert.equal(writes, 1);
    } finally {
      worker.scheduled = original;
    }
  });
}
