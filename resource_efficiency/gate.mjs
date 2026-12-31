import fs from "node:fs";

const [candidatePath, baselinePath, budgetPath] =
  process.argv.slice(2);

if (!candidatePath || !baselinePath || !budgetPath) {
  console.error(
    "Usage: node gate.mjs candidate baseline budgets"
  );
  process.exit(2);
}

const candidate = JSON.parse(
  fs.readFileSync(candidatePath, "utf8")
);

const baseline = JSON.parse(
  fs.readFileSync(baselinePath, "utf8")
);

const budgets = JSON.parse(
  fs.readFileSync(budgetPath, "utf8")
);

const failures = [];

for (const [sector, metrics] of
  Object.entries(candidate.sectors || {})) {

  const previous = baseline.sectors?.[sector];

  for (const [metric, limit] of
    Object.entries(budgets.limits)) {

    const value = metrics[metric];

    if (!Number.isFinite(value) || value < 0) {
      failures.push(
        `${sector}.${metric}: missing or invalid`
      );
      continue;
    }

    if (value > limit) {
      failures.push(
        `${sector}.${metric}: ${value} > ${limit}`
      );
    }

    if (previous &&
        Number.isFinite(previous[metric])) {

      const old = previous[metric];

      const permitted =
        old === 0
          ? 0
          : old *
            (1 +
              budgets.maximum_regression_percent /
                100);

      if (value > permitted) {
        failures.push(
          `${sector}.${metric}: regression ` +
          `${old} -> ${value}`
        );
      }
    }
  }
}

if (failures.length) {
  console.error("RESOURCE GATE FAILED");

  for (const failure of failures) {
    console.error(" -", failure);
  }

  process.exit(1);
}

console.log("RESOURCE GATE PASSED");
