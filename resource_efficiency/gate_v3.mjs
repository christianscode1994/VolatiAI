import fs from "node:fs";

const [
  candidatePath,
  baselinePath,
  budgetPath
] = process.argv.slice(2);

if (!candidatePath ||
    !baselinePath ||
    !budgetPath) {
  console.error(
    "Usage: node gate_v3.mjs candidate baseline budget"
  );
  process.exit(2);
}

function load(path) {
  return JSON.parse(
    fs.readFileSync(path, "utf8")
  );
}

const candidate = load(candidatePath);
const baseline = load(baselinePath);
const budget = load(budgetPath);

const failures = [];

if (candidate.version !== 3 ||
    baseline.version !== 3) {
  failures.push(
    "Schema version mismatch"
  );
}

const candidateSectors =
  Object.keys(candidate.sectors || {});

if (candidateSectors.length === 0) {
  failures.push(
    "No candidate sectors measured"
  );
}

for (const sector of candidateSectors) {
  const current =
    candidate.sectors[sector];

  const previous =
    baseline.sectors?.[sector];

  if (!previous) {
    failures.push(
      `${sector}: baseline missing`
    );
    continue;
  }

  for (const [metric, limit] of
    Object.entries(budget.limits || {})) {

    const value = current[metric];
    const old = previous[metric];

    if (!Number.isFinite(value) ||
        !Number.isFinite(old) ||
        value < 0 ||
        old < 0) {
      failures.push(
        `${sector}.${metric}: invalid measurement`
      );
      continue;
    }

    if (value > limit) {
      failures.push(
        `${sector}.${metric}: budget exceeded`
      );
    }

    const tolerance =
      budget.regression_percent ?? 0;

    const maximum =
      old === 0
        ? 0
        : old * (1 + tolerance / 100);

    if (value > maximum) {
      failures.push(
        `${sector}.${metric}: regression`
      );
    }
  }
}

if (failures.length) {
  console.error(
    "RESOURCE RELEASE GATE FAILED"
  );

  failures.forEach(
    failure => console.error(failure)
  );

  process.exit(1);
}

console.log(
  "RESOURCE RELEASE GATE PASSED"
);
