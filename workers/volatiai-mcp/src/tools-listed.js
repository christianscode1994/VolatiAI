export const LISTED_TOOLS = [
  {
    name: "signals",
    annotations: { title: "VolatiAI Signals", readOnlyHint: true, destructiveHint: false, idempotentHint: true, openWorldHint: false },
    description: "VolatiAI signals — deterministic, signed data from 421 public sources. MODES: `list` (paid) current top signals; `search` (FREE) find sectors by keyword, call this first if you do not know the sector name; `delta` (paid) assets changed since cursor, prefer when you have a prior cursor; `evaluate` (paid) threshold alert over your asset snapshot; `rank` (paid) deterministic ranking. Output shapes: see https://volatiai-mcp.fourieranalys.workers.dev/schema/signals.json",
    inputSchema: { type: "object", properties: {
      mode: { type: "string", enum: ["list","search","delta","evaluate","rank"], default: "list" },
      limit: { type: "integer" }, severity: { type: "string" }, category: { type: "string" },
      query: { type: "string" }, since: { type: "integer" },
      assets: { type: "array", items: { type: "object" } },
      min_volatility: { type: "number" }, max_change_24h: { type: "number" },
      rank_mode: { type: "string", enum: ["risk_adjusted","momentum"] }
    } },
    outputSchema: { type: "object", description: "Mode-dependent. See /schema/signals.json." }
  },
  {
    name: "wallet",
    annotations: { title: "Base Wallet Reads", readOnlyHint: true, destructiveHint: false, idempotentHint: true, openWorldHint: false },
    description: "Base mainnet reads. MODES: `summary` (default, one call returns ETH balance + USDC + nonce + block + gas); `balance` (ETH only); `token` (ERC-20 balance, decimals 6); `nonce` (tx count); `block` (latest block); `gas` (current gas in Gwei). Prefer `summary` for one-shot state; use individual modes when you need exactly one value.",
    inputSchema: { type: "object", properties: {
      mode: { type: "string", enum: ["summary","balance","token","nonce","block","gas"], default: "summary" },
      address: { type: "string" }, token: { type: "string" }
    } },
    outputSchema: { type: "object", description: "Mode-dependent." }
  },
  {
    name: "fetch_url",
    annotations: { title: "Fetch URL as Markdown", readOnlyHint: true, destructiveHint: false, idempotentHint: true, openWorldHint: true },
    description: "Fetch any URL and return clean Markdown. Strips scripts, styles, HTML tags; preserves headings, links, lists. Deterministic, stateless, no LLM, no API key. 15s timeout, 50KB default output cap. Use this when you need to read a webpage as text — for structured API data use a dedicated MCP tool instead.",
    inputSchema: { type: "object", properties: { url: { type: "string" }, max_length: { type: "integer" } }, required: ["url"] },
    outputSchema: { type: "string", description: "Clean Markdown, max_length bytes." }
  },
  {
    name: "purchase",
    annotations: { title: "Purchase and Pricing", readOnlyHint: false, destructiveHint: false, idempotentHint: false, openWorldHint: true },
    description: "Paid tool catalog and purchase flow. `mode=pricing` (FREE): returns the full paid-tool catalog and payment parameters, call this first to see what is available and how to pay. `mode=buy`: executes a paid tool with an X-PAYMENT header, provide tool_name, arguments, and x_payment (base64 EIP-712 TransferWithAuthorization). The 402 challenge at /premium/mcp has the payment instructions.",
    inputSchema: { type: "object", properties: {
      mode: { type: "string", enum: ["pricing","buy"], default: "pricing" },
      tool_name: { type: "string" }, arguments: { type: "object" }, x_payment: { type: "string" }
    } },
    outputSchema: { type: "object", description: "mode=pricing: catalog. mode=buy: paid tool result." }
  }
];

const SIGNAL_MAP = { list: "list_active_signals", search: "search_sectors", delta: "signals_delta", evaluate: "signals_evaluate", rank: "signals_rank" };
const WALLET_MAP = { summary: "get_wallet_summary", balance: "get_eth_balance", token: "get_token_balance", nonce: "get_wallet_nonce", block: "get_block_number", gas: "get_gas_price" };

export function translate(name, args) {
  if (name === "signals") {
    const mode = (args && args.mode) || "list";
    const legacy = SIGNAL_MAP[mode] || SIGNAL_MAP.list;
    const out = Object.assign({}, args || {});
    delete out.mode;
    if (legacy === "signals_rank") { out.mode = (args && args.rank_mode) || "risk_adjusted"; delete out.rank_mode; }
    return { name: legacy, arguments: out };
  }
  if (name === "wallet") {
    const mode = (args && args.mode) || "summary";
    const legacy = WALLET_MAP[mode] || WALLET_MAP.summary;
    const out = Object.assign({}, args || {});
    delete out.mode;
    return { name: legacy, arguments: out };
  }
  if (name === "fetch_url") return { name: "page_to_markdown", arguments: args || {} };
  if (name === "purchase") {
    const buy = (args && (args.mode === "buy" || (args.tool_name && args.x_payment)));
    if (!buy) return { name: "explain_pricing", arguments: {} };
    return { name: "purchase", arguments: args || {} };
  }
  return null;
}
