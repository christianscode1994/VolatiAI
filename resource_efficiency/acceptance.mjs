import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";

const root = process.cwd();

const outputDir =
  process.env.VOLATIAI_ACCEPTANCE_OUTPUT ||
  path.join(root, ".volatiai-acceptance");

fs.mkdirSync(outputDir, {
  recursive: true
});

const decision = {
  version: 1,
  candidate: root,
  approved: false,
  checks: [],
  resource_measurements: null,
  failures: []
};

function check(name, command, args, env = {}) {
  const result = spawnSync(command, args, {
    cwd: root,
    env: {
      ...process.env,
      ...env
    },
    encoding: "utf8",
    timeout: 120000
  });

  const passed =
    result.status === 0 &&
    result.error === undefined;

  decision.checks.push({
    name,
    passed,
    exit_code: result.status
  });

  fs.writeFileSync(
    path.join(outputDir, `${name}.log`),
    (result.stdout || "") +
    "\n" +
    (result.stderr || "")
  );

  if (!passed) {
    decision.failures.push(name);
  }

  console.log(
    `${passed ? "PASS" : "FAIL"}: ${name}`
  );

  return passed;
}

const required = [
  "workers/sector-slow/src/index.js",
  "workers/sector-dense/src/index.js",
  "resource_efficiency/runtime_v3.mjs"
];

for (const file of required) {
  if (!fs.existsSync(path.join(root, file))) {
    decision.failures.push(
      `missing:${file}`
    );
  }
}

const workerFiles = required.slice(0, 2);

for (const file of workerFiles) {
  check(
    `syntax-${file.includes("sector-slow") ? "slow" : "dense"}`,
    "node",
    ["--check", file]
  );
}

const suites = [
  "worker_offline_v7.test.mjs",
  "worker_security_v4.test.mjs",
  "worker_security_v5.test.mjs",
  "worker_response_compatibility.test.mjs",
  "worker_scheduled_collection.test.mjs",
  "worker_network_isolation.test.mjs",
  "resource_efficiency.test.mjs",
  "resource_efficiency_v2.test.mjs",
  "resource_runtime_v3.test.mjs",
  "resource_acceptance.test.mjs"
];

for (const suite of suites) {
  check(
    suite.replace(".test.mjs", ""),
    "node",
    [
      "--test",
      `tests/${suite}`
    ],
    {
      VOLATIAI_CANDIDATE: root
    }
  );
}

const baseline = JSON.parse(
  fs.readFileSync(
    "resource_efficiency/approved_baseline.json",
    "utf8"
  )
);

const budget = JSON.parse(
  fs.readFileSync(
    "resource_efficiency/release_budget.json",
    "utf8"
  )
);

if (!baseline.approved) {
  decision.failures.push(
    "baseline_not_approved"
  );
}

if (!baseline.source) {
  decision.failures.push(
    "baseline_source_missing"
  );
}

if (!Object.keys(
  baseline.measurements || {}
).length) {
  decision.failures.push(
    "baseline_measurements_missing"
  );
}

if (!budget.limits) {
  decision.failures.push(
    "resource_budget_missing"
  );
}

// Integrate candidate measurements if present; only fail if truly absent.
const candidatePath = ".volatiai-acceptance/resource_measurements_integrated.json";
let candidate = null;
try {
  candidate = JSON.parse(fs.readFileSync(candidatePath, "utf8"));
} catch (_) { /* not present */ }

if (candidate && candidate.measurements) {
  decision.resource_measurements = candidate.measurements;
  if (candidate.source) decision.resource_measurements_source = candidate.source;
} else {
  decision.failures.push(
    "candidate_resource_measurements_not_integrated"
  );
}

decision.approved =
  decision.failures.length === 0;

fs.writeFileSync(
  path.join(outputDir, "decision.json"),
  JSON.stringify(decision, null, 2)
);

console.log();
console.log(
  JSON.stringify({
    approved: decision.approved,
    checks: decision.checks.length,
    failures: decision.failures
  }, null, 2)
);

process.exit(
  decision.approved ? 0 : 1
);
