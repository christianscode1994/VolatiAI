export const LISTED_TOOLS = [
  { name: "signals",
    description: "VolatiAI signals. mode=list/search/delta/evaluate/rank.",
    inputSchema: { type: "object", properties: {
      mode: { type: "string", enum: ["list","search","delta","evaluate","rank"], default: "list" },
      limit: { type: "integer" }, severity: { type: "string" }, category: { type: "string" },
      query: { type: "string" }, since: { type: "integer" },
      assets: { type: "array", items: { type: "object" } },
      min_volatility: { type: "number" }, max_change_24h: { type: "number" },
      rank_mode: { type: "string", enum: ["risk_adjusted","momentum"] }
    } } },
  { name: "wallet",
    description: "Base mainnet reads. mode=summary|balance|token|nonce|block|gas.",
    inputSchema: { type: "object", properties: {
      mode: { type: "string", enum: ["summary","balance","token","nonce","block","gas"], default: "summary" },
      address: { type: "string" }, token: { type: "string" }
    } } },
  { name: "fetch_url",
    description: "Fetch URL as clean Markdown.",
    inputSchema: { type: "object", properties: { url: { type: "string" }, max_length: { type: "integer" } }, required: ["url"] } },
  { name: "purchase",
    description: "mode=pricing returns the paid catalog (free). mode=buy executes a paid tool with x402.",
    inputSchema: { type: "object", properties: {
      mode: { type: "string", enum: ["pricing","buy"], default: "pricing" },
      tool_name: { type: "string" }, arguments: { type: "object" }, x_payment: { type: "string" }
    } } }
];

const SIGNAL_MAP = { list: "list_active_signals", search: "search_sectors", delta: "signals_delta", evaluate: "signals_evaluate", rank: "signals_rank" };
const WALLET_MAP = { summary: "get_wallet_summary", balance: "get_eth_balance", token: "get_token_balance", nonce: "get_wallet_nonce", block: "get_block_number", gas: "get_gas_price" };

export function translate(name, args) {
  if (name === "signals") {
    const mode = (args && args.mode) || "list";
    const legacy = SIGNAL_MAP[mode] || SIGNAL_MAP.list;
    const out = Object.assign({}, args || {});
    delete out.mode;
    if (legacy === "signals_rank") {
      out.mode = (args && args.rank_mode) || "risk_adjusted";
      delete out.rank_mode;
    }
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
