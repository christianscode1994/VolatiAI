#!/usr/bin/env node
// Build-time generator. Zero runtime cost: all outputs are static strings
// embedded into the worker at deploy time. No KV, no D1, no R2.
import { createHash } from "node:crypto";
import { writeFileSync, mkdirSync } from "node:fs";
import { dirname } from "node:path";

const SITE = {
  origin: "https://volatiai-mcp.fourieranalys.workers.dev",
  domain: "volatiai-mcp.fourieranalys.workers.dev",
  displayName: "VolatiAI",
  description:
    "Serverless, stateless AI/DePIN intelligence for autonomous agents: market volatility, " +
    "social sentiment, developer activity, exchange depth. Keyless sources, no database, no PII.",
  version: "1.3.0",
  registryDescription: "Pay-per-use MCP tools for AI agents. USDC on Base via x402. No API keys.",   // bump alongside the worker release
  mcpUrl:      "https://volatiai-mcp.fourieranalys.workers.dev/mcp",
  premiumUrl:  "https://volatiai-mcp.fourieranalys.workers.dev/premium/mcp",
  formulasUrl: "https://volatiai-mcp.fourieranalys.workers.dev/premium/formulas",
  x402Url:     "https://volatiai-mcp.fourieranalys.workers.dev/.well-known/x402",
  repoUrl:     "https://github.com/christianscode1994/VolatiAI",
  serverName: "io.github.christianscode1994/volatiai-mcp",
};

const entries = [
  {
    identifier: `urn:air:${SITE.domain}:mcp:volatiai`,
    displayName: "VolatiAI MCP Server",
    type: "application/mcp-server-card+json",
    url: `${SITE.origin}/mcp/server-card`,
    description:
      "VolatiAI remote MCP server (SEP-2127 Server Card). Free stateless tools: signals_delta, " +
      "signals_evaluate, signals_rank, graph traversal and reasoning primitives. No auth, no KV.",
  },
  {
    identifier: `urn:air:${SITE.domain}:api:premium-signals`,
    displayName: "VolatiAI Premium Signals (x402)",
    type: "application/json",
    url: SITE.premiumUrl,
    description:
      "$0.005 per call, USDC on Base/Arc/Solana via x402. Returns a conformant 402 challenge " +
      "with three rails. Discovery: " + SITE.x402Url,
  },
  {
    identifier: `urn:air:${SITE.domain}:api:formulas`,
    displayName: "VolatiAI Formula Registry",
    type: "application/json",
    url: SITE.formulasUrl,
    description:
      "Published ranking/evaluation formulas with golden vectors. Verify any implementation " +
      "with @volatiai/conformance.",
  },
  {
    identifier: `urn:air:${SITE.domain}:knowledge:llms-txt`,
    displayName: "VolatiAI llms.txt",
    type: "text/plain",
    url: `${SITE.origin}/llms.txt`,
    description: "Curated index of VolatiAI endpoints, verification commands and protocol docs for LLM agents.",
  },
];

const aiCatalog = {
  specVersion: "1.0",
  host: { displayName: SITE.displayName, identifier: SITE.domain },
  entries,
};

// ARD 1.0 defines the served document as an AI Catalog document — same bytes at both paths.
const ardDoc = aiCatalog;

const serverCard = {
  name: SITE.serverName,
  version: SITE.version,
  title: "VolatiAI",
  description: SITE.description,
  websiteUrl: SITE.origin,
  repository: { url: SITE.repoUrl, source: "github" },
  remotes: [{ type: "streamable-http", url: SITE.mcpUrl }],
  _meta: {
    "io.volatiai/discovery": {
      premium: SITE.premiumUrl,
      formulas: SITE.formulasUrl,
      x402: SITE.x402Url,
    },
  },
};

const serverJson = {
  $schema: "https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json",
  name: SITE.serverName,
  title: "VolatiAI",
  description: SITE.registryDescription,
  version: SITE.version,
  websiteUrl: SITE.origin,
  repository: { url: SITE.repoUrl, source: "github" },
  remotes: [{ type: "streamable-http", url: SITE.mcpUrl }],
};

const tokenEconomics = {
  schemaVersion: "1.0",
  asOf: "2026-12-23",
  pricing: {
    perCallUsdc: "0.005",
    rails: ["eip155:8453", "eip155:5042", "solana:5eykt4UsFv8P8NJdTREpY1vzqKqZKvdp"],
    facilitatorFeePerCallUsdc: "0.001",
    medianX402CallUsdc: "0.01",
    p75X402CallUsdc: "0.10",
  },
  toolSurface: {
    measuredAt: "2026-12-23",
    toolsExposed: 14,
    schemaBytes: 4922,
    tokensPerTurnEstimate: 1230,
  },
  workflow: {
    volatiBrief: { calls: 1, priceUsdc: "0.005", facilitatorFeesUsdc: "0.001", outputTokens: 150 },
    naiveBrief: { calls: 3, priceUsdc: "0.015", facilitatorFeesUsdc: "0.003", toolSurfaceTokens: 1230, outputTokens: 450 },
    savingsPct: 56,
    savingsRatio: "2.3x-vs-self; 7.8x-vs-typical-competitor; 34x-vs-p75",
  },
  contentCache: { header: "X-Content-Hash", ifNoneMatchHeader: "If-None-Match", defaultFreshnessSeconds: 60 },
};

const llmsTxt = `# VolatiAI
> Serverless, stateless AI/DePIN intelligence for autonomous agents.

## Endpoints
- MCP (free, streamable HTTP): ${SITE.mcpUrl}
- MCP Server Card: ${SITE.origin}/mcp/server-card
- AI Catalog: ${SITE.origin}/.well-known/ai-catalog.json
- ARD manifest: ${SITE.origin}/.well-known/ard.json
- x402 discovery: ${SITE.x402Url}
- Premium MCP (x402, $0.005/call): ${SITE.premiumUrl}
- Formula registry: ${SITE.formulasUrl}

## Verify
\`\`\`bash
deno run -A jsr:@volatiai/conformance ${SITE.origin}
\`\`\`

## Notes
- No API keys, no database, no PII.
- All state lives in the caller; every response is deterministic.
`;

const etagOf = (s) => `"${createHash("sha256").update(s).digest("hex").slice(0, 16)}"`;
const json = (o) => JSON.stringify(o, null, 2);

const files = [
  ["/.well-known/ai-catalog.json",         "application/ai-catalog+json",      json(aiCatalog)],
  ["/.well-known/ard.json",                "application/ard+json",             json(ardDoc)],
  ["/mcp/server-card",                     "application/mcp-server-card+json", json(serverCard)],
  ["/.well-known/mcp/server-card.json",    "application/mcp-server-card+json", json(serverCard)],
  ["/.well-known/mcp-server-card.json",    "application/mcp-server-card+json", json(serverCard)],
  ["/token-economics.json", "application/json", JSON.stringify(tokenEconomics, null, 2)],
];

let out = `// AUTO-GENERATED by scripts/build-discovery.mjs — do not edit by hand.\n`;
out += `// Build-time static strings. No KV, no D1, no R2, no runtime generation.\n\n`;
out += `export const DISCOVERY = {\n`;
for (const [path, ct, body] of files) {
  const etag = etagOf(body);
  out += `  ${JSON.stringify(path)}: { ct: ${JSON.stringify(ct)}, etag: ${JSON.stringify(etag)}, body: ${JSON.stringify(body)} },\n`;
}
out += `};\n`;

const target = "workers/volatiai-mcp/src/discovery-manifests.js";
mkdirSync(dirname(target), { recursive: true });
writeFileSync(target, out);
writeFileSync("server.json", json(serverJson) + "\n");

console.log(`wrote ${target} (${files.length} paths, ${out.length} bytes)`);
console.log(`wrote server.json`);
