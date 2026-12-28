import test from "node:test";
import assert from "node:assert/strict";
import path from "node:path";
import { pathToFileURL } from "node:url";

const candidate = (process.env.VOLATIAI_CANDIDATE || process.env.VOLATIAI_BASELINE || process.cwd());
const baseline = process.env.VOLATIAI_BASELINE || process.cwd();

if (!candidate) throw new Error("VOLATIAI_CANDIDATE or VOLATIAI_BASELINE missing; repo root has no workers");

async function load(root, name) {
  return (
    await import(
      pathToFileURL(
        path.join(root, "workers", name, "src/index.js"),
      ).href
    )
  ).default;
}

function env() {
  return {
    RUN_TOKEN: "secret",
    SECTOR_KV: {
      async get() { return null; },
      async put() {},
      async delete() {},
      async list() { return { keys: [] }; },
    },
  };
}

for (const name of ["sector-slow", "sector-dense"]) {
  test(`${name}: public root response compatible`, async () => {
    const original = await load(baseline, name);
    const proposed = await load(candidate, name);

    const request = () => new Request("https://example.test/");

    const a = await original.fetch(request(), env(), {});
    const b = await proposed.fetch(request(), env(), {});

    assert.equal(a.status, b.status);
    assert.deepEqual(await a.json(), await b.json());
  });
}
