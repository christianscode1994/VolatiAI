# VolatiAI — Local-First Guide

VolatiAI is model-agnostic. The 4-tool / 345-token surface works with any
inference layer: hosted, local, or hybrid.

## Why local works

- Tool surface: **345 tokens** — fits in a 4K context window
- Deterministic outputs — no sampling, no model-dependent behavior
- MCP over streamable HTTP — standard protocol
- Same x402 payment, or stay on free tier

## Free tier quick-start

Get tools list (free):

    curl -s -X POST https://volatiai-mcp.fourieranalys.workers.dev/mcp \
      -H "content-type: application/json" \
      -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'

Pricing catalog (free):

    curl -s -X POST https://volatiai-mcp.fourieranalys.workers.dev/mcp \
      -H "content-type: application/json" \
      -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"purchase","arguments":{"mode":"pricing"}}}'

Search sectors (free):

    curl -s -X POST https://volatiai-mcp.fourieranalys.workers.dev/mcp \
      -H "content-type: application/json" \
      -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"signals","arguments":{"mode":"search","query":"bitcoin"}}}'

## Ollama

    export OLLAMA_MCP_SERVERS='[{"name":"volatiai","url":"https://volatiai-mcp.fourieranalys.workers.dev/mcp"}]'
    ollama run llama3.3:70b

## llama.cpp

    llama-server -m <your-model>.gguf --port 8080

## LM Studio

Settings -> Developer -> MCP Servers -> Add
- URL: https://volatiai-mcp.fourieranalys.workers.dev/mcp
- Transport: HTTP

## Verification

    deno run -A jsr:@volatiai/conformance https://volatiai-mcp.fourieranalys.workers.dev

## Discovery endpoints

- MCP Server Card: https://volatiai-mcp.fourieranalys.workers.dev/mcp/server-card
- Agent Skill: https://volatiai-mcp.fourieranalys.workers.dev/skills/volatiai/SKILL.md
- Agent Plugin: https://volatiai-mcp.fourieranalys.workers.dev/skills/volatiai/plugin.json
- A2A Agent Card: https://volatiai-mcp.fourieranalys.workers.dev/.well-known/agent-card.json
- AI Catalog: https://volatiai-mcp.fourieranalys.workers.dev/.well-known/ai-catalog.json
- Tool Integrity: https://volatiai-mcp.fourieranalys.workers.dev/.well-known/volatiai-tools.json
