# VolatiAI — Token Economics Triumph Card

## The claim

Buyers pay **2.3x less** for the same workflow using the composite `signals_brief` endpoint (rank+evaluate+delta in one call), and **up to ~30x less** vs a typical x402 competitor with a larger tool surface and p75 pricing.

## Measured tool surface

`curl -s -X POST https://volatiai-mcp.fourieranalys.workers.dev/mcp -H "Content-Type: application/json" -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | jq -c '.result.tools' | wc -c`
→ **4,922 bytes → 1,230 tokens**

Honest, re-checkable, no hardcoded guesses. See live at https://volatiai-mcp.fourieranalys.workers.dev/token-economics.json

## Pricing

| | VolatiAI | x402 median | x402 p75 |
|---|---|---|---|
| Per call | **$0.005** | $0.01 | $0.10 |
| Facilitator fee | $0.001 | $0.001 | $0.001 |

## Comparison 1 — same VolatiAI server, composite vs 3 calls

Assumes $3/M input tokens. Schema loaded once per conversation.

| | Composite `signals_brief` | 3 separate calls |
|---|---|---|
| Schema (1,230 tok) | $0.00369 | $0.00369 |
| API calls | $0.005 | $0.015 |
| Fees | $0.001 | $0.003 |
| Output (150 vs 450 tok) | $0.00045 | $0.00135 |
| **Total** | **$0.0101** | **$0.0230** |

**Savings: 56% (2.3x).**

## Comparison 2 — VolatiAI brief vs typical x402 competitor

Competitor assumptions: 30 tools x ~500 tok = 15,000 schema tokens, $0.01/call median, verbose output.

| | VolatiAI brief | Competitor |
|---|---|---|
| Schema | $0.00369 | $0.045 |
| API cost | $0.006 | $0.033 |
| Output | $0.00045 | $0.00135 |
| **Total** | **$0.0101** | **~$0.079** |

**Savings: 87% (7.8x).**

## Comparison 3 — vs p75-priced competitor

Competitor at $0.10/call, 30 tools, 3 calls per workflow:

| | VolatiAI brief | p75 competitor |
|---|---|---|
| Total | $0.0101 | ~$0.34 |

**Savings: 97% (34x).**

## Why competitors cannot match

1. **Composite endpoint** — 3 calls to 1 cuts per-call fee overhead 3x.
2. **Measured small tool surface** — 14 tools x 350 bytes = 1,230 tok vs typical 15,000.
3. **Compact JSON output** — no pretty-print, no verbose wrappers.
4. **Content-hash cache** — repeat calls within 60s return 304, no payment.
5. **Zero state** — no KV, no database, zero marginal operating cost.

## Live discovery endpoints

- /token-economics.json — measured values (this document`s source)
- /mcp/server-card — SEP-2127 server card
- /.well-known/ai-catalog.json — AI Catalog manifest
- /.well-known/ard.json — ARD manifest
- /.well-known/x402 — x402 payment discovery
- /llms.txt — curated agent index

## The single line

> Composite `signals_brief` is **2.3x cheaper** than 3 separate VolatiAI calls. Against a typical x402 competitor with a 30-tool surface, the gap widens to **7.8x**. Against p75 pricing, **34x**.
