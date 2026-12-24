# START — VolatiAI in 60 seconds

> Deterministic, signed intelligence for autonomous agents. 421 public data sources. No API keys.

## Verify first (5 seconds)

    deno run -A jsr:@volatiai/conformance https://volatiai-mcp.fourieranalys.workers.dev

Expect `7/7 vectors passed`. That is 7 golden vectors against rank, evaluate, and delta — proves the endpoint actually works before you write any integration code.

## Choose your path

| I am... | Start here |
|---|---|
| An agent (LLM) doing discovery | llms.txt -> ai-catalog.json -> /mcp/server-card |
| A developer wiring Claude/Cursor/Codex | Client setup below |
| Running local LLMs (Ollama/llama.cpp) | [LOCAL-FIRST.md](./LOCAL-FIRST.md) |
| Auditing tool integrity | /.well-known/volatiai-tools.json |
| Understanding the data | /schema/sectors.json, /schema/signals.json |

## First call (free)

    curl -s -X POST https://volatiai-mcp.fourieranalys.workers.dev/mcp \
      -H "content-type: application/json" \
      -d "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"tools/list\"}"

Returns 4 tools. Free.

Paid catalog (also free):

    curl -s -X POST https://volatiai-mcp.fourieranalys.workers.dev/mcp \
      -H "content-type: application/json" \
      -d "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"tools/call\",\"params\":{\"name\":\"purchase\",\"arguments\":{\"mode\":\"pricing\"}}}"

## First paid call (needs x402)

1. POST `/premium/mcp` with a tools/call body -> **402** with 3 payment rails (Base, Arc, Solana)
2. Sign EIP-712 TransferWithAuthorization for your chosen rail
3. Resend with `X-PAYMENT: <base64 JSON>` header

Full x402 discovery: `/.well-known/x402` (v2, 3 rails, extension metadata).

## How it works

    421 public data sources
            |
            v
    workers (cron) --> Ed25519 signed snapshot --> MCP tools
                                                        |
                                    +-------------------+-------------------+
                                    |                                       |
                               FREE tier                                PAID tier
                               tools/list                              /premium/mcp
                               signals mode=search                     402 -> x402 -> result
                               purchase mode=pricing

## Client setup

### Claude Desktop

Settings -> Connectors -> Add MCP Server:
- URL: https://volatiai-mcp.fourieranalys.workers.dev/mcp
- Transport: HTTP

### Cursor

`.cursor/mcp.json`:

    {
      "mcpServers": {
        "volatiai": {
          "url": "https://volatiai-mcp.fourieranalys.workers.dev/mcp"
        }
      }
    }

### Codex / generic MCP client

HTTP transport, POST JSON-RPC 2.0 to `/mcp`.

## What is free vs paid

**Free:**
- tools/list, initialize, notifications/*, ping
- purchase mode=pricing (see paid catalog)
- signals mode=search (find sectors)

**Paid ($0.005/call, x402):**
- signals mode=list | delta | evaluate | rank
- wallet (all modes)
- fetch_url
- purchase mode=buy

## Where everything lives

| Path | What |
|---|---|
| /llms.txt | Agent-facing index |
| /.well-known/ai-catalog.json | AI Catalog (9 entries) |
| /.well-known/ard.json | ARD (same doc) |
| /mcp/server-card | SEP-2127 Server Card |
| /.well-known/agent-card.json | A2A Agent Card |
| /.well-known/volatiai-tools.json | Tool integrity hashes |
| /skills/volatiai/SKILL.md | Agent Skill |
| /skills/volatiai/plugin.json | Agent Plugin |
| /schema/sectors.json | 421 sectors |
| /schema/signals.json | Signal modes |
| /token-economics.json | Token cost analysis |
| /.well-known/x402 | x402 discovery (v2, 3 rails) |
| /robots.txt | Agentmap + sitemap |
| /sitemap.xml | Full URL index |

## Troubleshoot

- **402 on first call?** You called a paid tool. Use a free path (tools/list, signals mode=search, purchase mode=pricing) or pay via x402.
- **Conformance fails?** Paste the output — 7/7 golden vectors must pass.
- **Tool description does not match behavior?** Check /.well-known/volatiai-tools.json — SHA-256 of each tool definition.
- **Pricing mismatch?** Trust the 402 challenge (maxAmountRequired) over any text field.
