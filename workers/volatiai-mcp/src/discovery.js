import { DISCOVERY } from "./discovery-manifests.js";

export function handleDiscovery(request, url) {
  const hit = DISCOVERY[url.pathname];
  if (!hit) return null;

  const headers = {
    "Content-Type": hit.ct,
    "Cache-Control": "public, max-age=300",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET, HEAD, OPTIONS",
    "Access-Control-Allow-Headers": "If-None-Match",
    "Access-Control-Expose-Headers": "ETag",
    ETag: hit.etag,
    "Link": '</.well-known/ard.json>; rel="ard", </.well-known/ai-catalog.json>; rel="ai-catalog"',
  };

  if (request.method === "OPTIONS") return new Response(null, { status: 204, headers });
  if (request.method === "HEAD")    return new Response(null, { status: 200, headers });
  if (request.method !== "GET")     return new Response(null, {
    status: 405, headers: { ...headers, Allow: "GET, HEAD, OPTIONS" },
  });

  const inm = request.headers.get("If-None-Match");
  if (inm && (inm === hit.etag || inm === "*")) return new Response(null, { status: 304, headers });

  return new Response(hit.body, { status: 200, headers });
}


export function getDiscoveryBody(pathname) {
  const hit = DISCOVERY[pathname];
  return hit ? hit.body : null;
}
