# VolatiAI — Token Economics Triumph Card

## The claim

Buyers pay **10-11x less per workflow** with VolatiAI than alternatives.

## The math

### Pricing

| | VolatiAI | x402 median | x402 p75 |
|---|---|---|---|
| Per call | **$0.005** | $0.01-0.10 | $0.10 |
| Facilitator fee | $0.001 | $0.001 | $0.001 |

VolatiAI sits **below the x402 median** and **20x below p75**.

### Workflow cost — one brief (rank + evaluate + delta)

**VolatiAI brief** (one call):
- 1 call x $0.005 = $0.005
- 1 fee x $0.001 = $0.001
- Output tokens ~150 x $3/M = $0.00045
- **Total: ~$0.0065**

**Naive alternative** (three separate calls):
- 3 calls x $0.005 = $0.015
- 3 fees x $0.001 = $0.003
- Tool-schema tokens loaded every turn: ~15,000 est = $0.045
- Output tokens ~450 x $3/M = $0.00135
- **Total: ~$0.064**

**Savings: ~90% — 10x cheaper per brief.**

## Why competitors cannot match

1. Per-call facilitator fees compound — composite brief cuts call count 3-to-1.
2. Every MCP tool ~500 tokens x 30 = ~15,000 tokens loaded per turn, paid whether used or not.
3. Output defaults to compact JSON.
4. Content-hash cache (X-Content-Hash + If-None-Match) returns 304 with no payment.

## Measured state

Live at https://volatiai-mcp.fourieranalys.workers.dev/token-economics.json

## The single line

> A VolatiAI brief costs $0.005 + 150 tokens. The same workflow from a typical x402 competitor costs $0.015 + 15,000 tokens + 3 fees. That is 10x.
