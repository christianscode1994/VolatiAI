#!/usr/bin/env node
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { dirname } from "node:path";

const SITE = {
  origin: "https://volatiai-mcp.fourieranalys.workers.dev",
  domain: "volatiai-mcp.fourieranalys.workers.dev",
  displayName: "VolatiAI",
  description: "Serverless, stateless AI/DePIN intelligence for autonomous agents.",
  version: "1.3.0",
  registryDescription: "Pay-per-use MCP tools for AI agents. USDC on Base via x402. No API keys.",
  mcpUrl: "https://volatiai-mcp.fourieranalys.workers.dev/mcp",
  premiumUrl: "https://volatiai-mcp.fourieranalys.workers.dev/premium/mcp",
  formulasUrl: "https://volatiai-mcp.fourieranalys.workers.dev/premium/formulas",
  x402Url: "https://volatiai-mcp.fourieranalys.workers.dev/.well-known/x402",
  repoUrl: "https://github.com/christianscode1994/VolatiAI",
  serverName: "io.github.christianscode1994/volatiai-mcp",
  skillUrl: "https://volatiai-mcp.fourieranalys.workers.dev/skills/volatiai/SKILL.md",
  pluginUrl: "https://volatiai-mcp.fourieranalys.workers.dev/skills/volatiai/plugin.json",
  agentCardUrl: "https://volatiai-mcp.fourieranalys.workers.dev/.well-known/agent-card.json",
  toolIntegrityUrl: "https://volatiai-mcp.fourieranalys.workers.dev/.well-known/volatiai-tools.json",
  sectorSchemaUrl: "https://volatiai-mcp.fourieranalys.workers.dev/schema/sectors.json",
  signalSchemaUrl: "https://volatiai-mcp.fourieranalys.workers.dev/schema/signals.json",
};

async function fetchLiveTools() {
  try {
    const r = await fetch(SITE.mcpUrl, {
      method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/list" }),
    });
    const d = await r.json();
    return (d.result && d.result.tools) || [];
  } catch (e) { console.error("fetchLiveTools:", e.message); return []; }
}

function canon(o) {
  if (o === null || typeof o !== "object") return o;
  if (Array.isArray(o)) return o.map(canon);
  const out = {};
  for (const k of Object.keys(o).sort()) out[k] = canon(o[k]);
  return out;
}
const sha = (s) => createHash("sha256").update(s).digest("hex");

const liveTools = await fetchLiveTools();
const toolHashes = liveTools.map((t) => ({
  name: t.name,
  sha256: sha(JSON.stringify(canon(t))),
  bytes: JSON.stringify(t).length,
}));

const toolIntegrity = {
  schemaVersion: "1.0",
  asOf: new Date().toISOString(),
  canonicalization: "sha256(JSON.stringify(obj, sorted-keys, no-whitespace))",
  verify_instructions: [
    "1. POST " + SITE.mcpUrl + " with tools/list",
    "2. canonicalize (recursively sort keys), sha256 minified JSON",
    "3. Compare against .tools[].sha256",
    "4. Alert on mismatch — detects rug-pull (description changed after approval)",
  ],
  tool_count: toolHashes.length,
  tools: toolHashes,
};

const skillMd = `---
name: volatiai
description: Deterministic, verifiable intelligence for autonomous agents. Pay-per-use signals from 421 public data sources, signed Ed25519.
version: ${SITE.version}
license: MIT
---

# VolatiAI Agent Skill

## When to use
- Verifiable provenance for downstream agents
- Stateless, keyless access to market/social/developer signals
- Cryptographically verifiable responses
- Threshold evaluation, ranking, or cursor delta

## When NOT to use
- Predictive ML scores (VolatiAI is deterministic)
- Hosted inference (bring your own model)
- Execution or custody (data-only)

## Endpoints
- Free MCP: ${SITE.mcpUrl}
- Paid MCP: ${SITE.premiumUrl} — $0.005/call, x402
- Formula registry: ${SITE.formulasUrl}

## Verification
\`\`\`bash
deno run -A jsr:@volatiai/conformance ${SITE.origin}
\`\`\`

## Tool integrity
${SITE.toolIntegrityUrl} — SHA-256 of each tool definition. Pin on registration; alert on mismatch.
`;

const pluginJson = {
  name: "volatiai", version: SITE.version, description: SITE.description,
  license: "MIT", homepage: SITE.origin,
  repository: { type: "git", url: SITE.repoUrl },
  skills: ["SKILL.md"],
  mcpServers: { volatiai: { type: "http", url: SITE.mcpUrl, transport: "streamable-http", description: "VolatiAI MCP (4 tools, 345 tokens)" } },
  metadata: { serverName: SITE.serverName, toolCount: 4, tokenBudget: 345, pricing: "0.005 USDC/call" },
};

const agentCard = {
  name: "VolatiAI", description: SITE.description, url: SITE.origin, version: SITE.version,
  documentationUrl: `${SITE.origin}/llms.txt`,
  capabilities: { streaming: false, pushNotifications: false, stateTransitionHistory: false },
  defaultInputModes: ["text", "application/json"], defaultOutputModes: ["text", "application/json"],
  skills: [
    { id: "signals.list", name: "List active signals", description: "Top signals across 421 public data sources", examples: ["Top signals right now"], tags: ["signals", "data"] },
    { id: "signals.rank", name: "Rank assets", description: "Deterministic ranking by published formulas", examples: ["Rank BTC/ETH/XRP by risk-adjusted score"], tags: ["rank", "crypto"] },
    { id: "signals.evaluate", name: "Threshold evaluation", description: "Pure-function alert evaluator", examples: ["Alert if volatility > 5 and price_change_24h < -3"], tags: ["alert"] },
    { id: "signals.delta", name: "Cursor delta feed", description: "Assets changed since cursor", examples: ["What changed since cursor 1794692893"], tags: ["delta"] },
  ],
  securitySchemes: { x402: { type: "http", scheme: "x402", description: "USDC per call via EIP-712", discoveryUrl: SITE.x402Url } },
  security: [{ x402: [] }],
};

let sectorList = [];
try {
  const raw = readFileSync("config/active_sectors.json", "utf8");
  const parsed = JSON.parse(raw);
  sectorList = Array.isArray(parsed) ? parsed : Object.keys(parsed);
} catch (e) { console.error("active_sectors.json:", e.message); }

const sectorSchema = {
  schemaVersion: "1.0", asOf: new Date().toISOString(),
  source: "config/active_sectors.json", count: sectorList.length,
  description: "Public data sectors monitored by VolatiAI. One or more workers per sector polls a keyless public source.",
  sectors: sectorList,
};

const signalSchema = {
  schemaVersion: "1.0", asOf: new Date().toISOString(),
  modes: [
    { mode: "list", tool: "signals", mapsTo: "list_active_signals", free: false, description: "Top signals", output: { signals: [{ sector: "string", score: "number" }] } },
    { mode: "search", tool: "signals", mapsTo: "search_sectors", free: true, description: "Search sectors by keyword", input: { query: "string" }, output: { results: [{ sector: "string", score: "number" }] } },
    { mode: "delta", tool: "signals", mapsTo: "signals_delta", free: false, input: { since: "integer (unix seconds)" }, output: { since: "integer", next_cursor: "integer", changed_count: "integer", changed: "array" } },
    { mode: "evaluate", tool: "signals", mapsTo: "signals_evaluate", free: false, input: { assets: "array", min_volatility: "number", max_change_24h: "number" }, output: { alert: "boolean", matched: "array", policy_version: "evaluate-v1" } },
    { mode: "rank", tool: "signals", mapsTo: "signals_rank", free: false, input: { mode: "risk_adjusted|momentum", assets: "array" }, output: { ranked: [{ symbol: "string", name: "string", score: "number" }] } },
  ],
  units: { volatility: "percent", price_change_1h: "percent", price_change_24h: "percent", price_change_7d: "percent" },
  freshness: { delta_cursor: "unix seconds", cache_ttl_seconds: 60, cache_header: "X-Content-Hash", if_none_match: "returns 304 if unchanged" },
};

const entries = [
  { identifier: `urn:air:${SITE.domain}:mcp:volatiai`, displayName: "VolatiAI MCP Server", type: "application/mcp-server-card+json", url: `${SITE.origin}/mcp/server-card`, description: "VolatiAI remote MCP server. 4 tools, 345 tokens." },
  { identifier: `urn:air:${SITE.domain}:skill:volatiai`, displayName: "VolatiAI Agent Skill", type: "text/markdown", url: SITE.skillUrl, description: "Agent Skill (SKILL.md)." },
  { identifier: `urn:air:${SITE.domain}:plugin:volatiai`, displayName: "VolatiAI Agent Plugin", type: "application/json", url: SITE.pluginUrl, description: "Agent Plugin manifest." },
  { identifier: `urn:air:${SITE.domain}:a2a:volatiai`, displayName: "VolatiAI A2A Agent Card", type: "application/json", url: SITE.agentCardUrl, description: "A2A v1.0 agent card." },
  { identifier: `urn:air:${SITE.domain}:api:premium-signals`, displayName: "VolatiAI Premium Signals (x402)", type: "application/json", url: SITE.premiumUrl, description: "$0.005 per call, USDC via x402." },
  { identifier: `urn:air:${SITE.domain}:api:formulas`, displayName: "VolatiAI Formula Registry", type: "application/json", url: SITE.formulasUrl, description: "Published formulas with golden vectors." },
  { identifier: `urn:air:${SITE.domain}:schema:tools`, displayName: "Tool Integrity Manifest", type: "application/json", url: SITE.toolIntegrityUrl, description: "SHA-256 of each tool definition." },
  { identifier: `urn:air:${SITE.domain}:schema:sectors`, displayName: "Sector Schema", type: "application/json", url: SITE.sectorSchemaUrl, description: "All 421 public data sectors." },
  { identifier: `urn:air:${SITE.domain}:schema:signals`, displayName: "Signal Schema", type: "application/json", url: SITE.signalSchemaUrl, description: "Signal modes, units, freshness." },
];

const aiCatalog = { specVersion: "1.0", host: { displayName: SITE.displayName, identifier: SITE.domain }, entries };
const ardDoc = aiCatalog;
const serverCard = {
  name: SITE.serverName, version: SITE.version, title: "VolatiAI", description: SITE.description,
  websiteUrl: SITE.origin, repository: { url: SITE.repoUrl, source: "github" },
  remotes: [{ type: "streamable-http", url: SITE.mcpUrl }],
  _meta: { "io.volatiai/discovery": { premium: SITE.premiumUrl, formulas: SITE.formulasUrl, x402: SITE.x402Url, skill: SITE.skillUrl, plugin: SITE.pluginUrl, agentCard: SITE.agentCardUrl, toolIntegrity: SITE.toolIntegrityUrl } },
};
const serverJson = {
  $schema: "https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json",
  name: SITE.serverName, title: "VolatiAI", description: SITE.registryDescription,
  version: SITE.version, websiteUrl: SITE.origin,
  repository: { url: SITE.repoUrl, source: "github" },
  remotes: [{ type: "streamable-http", url: SITE.mcpUrl }],
};
const tokenEconomics = {
  schemaVersion: "1.0", asOf: new Date().toISOString(),
  pricing: { perCallUsdc: "0.005", rails: ["eip155:8453", "eip155:5042", "solana:5eykt4UsFv8P8NJdTREpY1vzqKqZKvdp"], facilitatorFeePerCallUsdc: "0.001", medianX402CallUsdc: "0.01", p75X402CallUsdc: "0.10" },
  toolSurface: { measuredAt: new Date().toISOString(), toolsExposed: 4, schemaBytes: 1380, tokensPerTurnEstimate: 345 },
  workflow: { volatiBrief: { calls: 1, priceUsdc: "0.005", facilitatorFeesUsdc: "0.001", outputTokens: 150 }, naiveBrief: { calls: 3, priceUsdc: "0.015", facilitatorFeesUsdc: "0.003", toolSurfaceTokens: 345, outputTokens: 450 }, savingsPct: 56, savingsRatio: "2.3x-vs-self; 7.8x-vs-typical-competitor; 34x-vs-p75" },
  contentCache: { header: "X-Content-Hash", ifNoneMatchHeader: "If-None-Match", defaultFreshnessSeconds: 60 },
};
const llmsTxt = `# VolatiAI
> Serverless, stateless AI/DePIN intelligence for autonomous agents.

## Discovery
- MCP Server Card: ${SITE.origin}/mcp/server-card
- Agent Skill: ${SITE.skillUrl}
- Agent Plugin: ${SITE.pluginUrl}
- A2A Agent Card: ${SITE.agentCardUrl}
- AI Catalog: ${SITE.origin}/.well-known/ai-catalog.json
- ARD manifest: ${SITE.origin}/.well-known/ard.json
- x402 discovery: ${SITE.x402Url}
- Tool integrity: ${SITE.toolIntegrityUrl}
- Sector schema: ${SITE.sectorSchemaUrl}
- Signal schema: ${SITE.signalSchemaUrl}
- Token economics: ${SITE.origin}/token-economics.json

## Endpoints
- MCP (free tier): ${SITE.mcpUrl}
- Premium MCP (x402): ${SITE.premiumUrl}
- Formula registry: ${SITE.formulasUrl}

## Verify
\`\`\`bash
deno run -A jsr:@volatiai/conformance ${SITE.origin}
\`\`\`
`;

const etagOf = (s) => `"${createHash("sha256").update(s).digest("hex").slice(0, 16)}"`;
const json = (o) => JSON.stringify(o, null, 2);

const files = [
  ["/.well-known/ai-catalog.json",      "application/ai-catalog+json",      json(aiCatalog)],
  ["/.well-known/ard.json",             "application/ard+json",             json(ardDoc)],
  ["/mcp/server-card",                  "application/mcp-server-card+json", json(serverCard)],
  ["/.well-known/mcp/server-card.json", "application/mcp-server-card+json", json(serverCard)],
  ["/.well-known/mcp-server-card.json", "application/mcp-server-card+json", json(serverCard)],
  ["/skills/volatiai/SKILL.md",         "text/markdown; charset=utf-8",     skillMd],
  ["/skills/volatiai/plugin.json",      "application/json",                 json(pluginJson)],
  ["/.well-known/agent-card.json",      "application/json",                 json(agentCard)],
  ["/.well-known/volatiai-tools.json",  "application/json",                 json(toolIntegrity)],
  ["/schema/sectors.json",              "application/json",                 json(sectorSchema)],
  ["/schema/signals.json",              "application/json",                 json(signalSchema)],
  ["/token-economics.json",             "application/json",                 json(tokenEconomics)],
  ["/llms.txt",                         "text/plain; charset=utf-8",        llmsTxt],
];

let out = `// AUTO-GENERATED by scripts/build-discovery.mjs — do not edit by hand.\n// Build-time static strings. No KV, no D1, no R2.\n\nexport const DISCOVERY = {\n`;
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
