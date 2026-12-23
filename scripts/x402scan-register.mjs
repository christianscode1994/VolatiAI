#!/usr/bin/env node
import { generatePrivateKey, privateKeyToAccount } from "viem/accounts";
import { randomBytes } from "node:crypto";
import { readFileSync, writeFileSync, existsSync, chmodSync } from "node:fs";

const BASE = "https://www.x402scan.com";
const ORIGIN = process.env.VOLATIAI_ORIGIN || "https://volatiai-mcp.fourieranalys.workers.dev";
const WALLET_FILE = ".x402scan-wallet";

let pk = process.env.X402SCAN_WALLET_KEY;
if (!pk) {
  if (existsSync(WALLET_FILE)) pk = readFileSync(WALLET_FILE, "utf8").trim();
  else {
    pk = generatePrivateKey();
    writeFileSync(WALLET_FILE, pk + "\n");
    try { chmodSync(WALLET_FILE, 0o600); } catch {}
    console.log("generated identity wallet ->", WALLET_FILE);
  }
}
const account = privateKeyToAccount(pk);
console.log("wallet:", account.address);

const b64 = (o) => Buffer.from(JSON.stringify(o)).toString("base64");

async function post(path, body, headers = {}) {
  const r = await fetch(BASE + path, {
    method: "POST",
    headers: { "content-type": "application/json", ...headers },
    body: JSON.stringify(body),
  });
  const text = await r.text();
  let json = null; try { json = JSON.parse(text); } catch {}
  return { status: r.status, json, text, headers: r.headers };
}

function challengeFrom(res) {
  if (res.json && res.json.extensions && res.json.extensions["sign-in-with-x"]) return res.json;
  const h = res.headers.get("payment-required") || res.headers.get("PAYMENT-REQUIRED");
  if (h) { try { return JSON.parse(Buffer.from(h, "base64").toString("utf8")); } catch {} }
  return null;
}

function pickChain(info) {
  const cands = [];
  if (typeof info.chainId === "string") cands.push(info.chainId);
  if (Array.isArray(info.chainId)) cands.push(...info.chainId);
  if (Array.isArray(info.supportedChains)) for (const c of info.supportedChains) cands.push(c.chainId || c);
  if (Array.isArray(info.network)) cands.push(...info.network);
  const base = cands.find((c) => String(c).endsWith("8453")) || cands[0] || "eip155:8453";
  const num = String(base).split(":").pop();
  return { caip: "eip155:" + num, num };
}

function siweMessage(o) {
  const lines = [
    o.domain + " wants you to sign in with your Ethereum account:",
    o.address,
    "",
    o.statement || "",
    "",
    "URI: " + o.uri,
    "Version: " + o.version,
    "Chain ID: " + o.chainIdNum,
    "Nonce: " + o.nonce,
    "Issued At: " + o.issuedAt,
  ];
  if (o.expirationTime) lines.push("Expiration Time: " + o.expirationTime);
  if (o.notBefore) lines.push("Not Before: " + o.notBefore);
  if (o.requestId) lines.push("Request ID: " + o.requestId);
  if (o.resources && o.resources.length) {
    lines.push("Resources:");
    for (const r of o.resources) lines.push("- " + r);
  }
  return lines.join("\n");
}

async function register(path, body) {
  const first = await post(path, body);
  if (first.status !== 402) return { res: first };
  const ch = challengeFrom(first);
  if (!ch) throw new Error("402 without sign-in-with-x challenge: " + first.text.slice(0, 300));
  const info = (ch.extensions && ch.extensions["sign-in-with-x"] && ch.extensions["sign-in-with-x"].info) || {};
  const { caip, num } = pickChain(info);
  const nonce = info.nonce && info.nonce !== "dynamic" ? info.nonce : randomBytes(16).toString("hex");
  const issuedAt = info.issuedAt || new Date().toISOString();
  const expirationTime = info.expirationTime || new Date(Date.now() + 300000).toISOString();
  const domain = info.domain || new URL(ORIGIN).hostname;
  const uri = info.uri || ORIGIN;
  const version = info.version || "1";
  const statement = info.statement || "";
  const resources = info.resources || [uri];
  const message = siweMessage({ domain, address: account.address, statement, uri, version, chainIdNum: num, nonce, issuedAt, expirationTime, resources });
  const signature = await account.signMessage({ message });
  const payload = { domain, address: account.address, statement, uri, version, chainId: caip, type: "eip191", nonce, issuedAt, expirationTime, resources, signature };
  const retry = await post(path, body, { "SIGN-IN-WITH-X": b64(payload) });
  return { res: retry, challenge: ch };
}

const tries = [
  ["/api/x402/registry/register-origin", { origin: ORIGIN }],
  ["/api/x402/registry/register", { url: ORIGIN + "/premium/mcp" }],
];

let ok = false;
for (const [path, body] of tries) {
  try {
    const { res } = await register(path, body);
    console.log(path, "->", res.status, res.text.slice(0, 500));
    if (res.status >= 200 && res.status < 300) { ok = true; break; }
  } catch (e) {
    console.error(path, "ERR", e.message);
  }
}
process.exit(ok ? 0 : 1);
