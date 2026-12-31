import fs from "node:fs";

const [candidateFile, baselineFile, budgetFile] =
  process.argv.slice(2);

if (!candidateFile ||
    !baselineFile ||
    !budgetFile) {
  console.error(
    "Usage: node gate_v2.mjs candidate baseline budgets"
  );
  process.exit(2);
}

const read = path =>
  JSON.parse(fs.readFileSync(path, "utf8"));

const candidate = read(candidateFile);
const baseline = read(baselineFile);
const budgets = read(budgetFile);

const failures = [];

if (candidate.version !== 2) {
  failures.push("Candidate schema version must be 2");
}

if (baseline.version !== 2) {
  failures.push("Baseline schema version must be 2");
}

const sectors = Object.keys(
  candidate.sectors || {}
);

if (sectors.length === 0) {
  failures.push("Candidate contains no sectors");
}

for (const sector of sectors) {
  const current = candidate.sectors[sector];
  const previous = baseline.sectors?.[sector];

  if (!previous) {
    failures.push(
      `${sector}: missing baseline`
    );
    continue;
  }

  for (const [metric, limit] of
    Object.entries(budgets.limits || {})) {

    const value = current[metric];
    const old = previous[metric];

    if (!Number.isFinite(value) ||
        value < 0) {
      failures.push(
        `${sector}.${metric}: invalid candidate`
      );
      continue;
    }

    if (!Number.isFinite(old) ||
        old < 0) {
      failures.push(
        `${sector}.${metric}: invalid baseline`
      );
      continue;
    }

    if (value > limit) {
      failures.push(
        `${sector}.${metric}: budget exceeded`
      );
    }

    const tolerance =
      budgets.maximum_regression_percent || 0;

    const permitted =
      old * (1 + tolerance / 100);

    if (value > permitted) {
      failures.push(
        `${sector}.${metric}: regression ` +
        `${old} -> ${value}`
      );
    }
  }
}

if (failures.length) {
  console.error("RESOURCE GATE V2 FAILED");

  for (const failure of failures) {
    console.error(" -", failure);
  }

  process.exit(1);
}

console.log("RESOURCE GATE V2 PASSED");
