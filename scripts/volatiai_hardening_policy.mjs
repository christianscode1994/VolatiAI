export function authorized(request, env) {
  const header = request.headers.get("authorization") || "";
  const match = /^Bearer ([^\s]+)$/.exec(header);

  if (!match || !env.RUN_TOKEN) return false;

  return match[1] === env.RUN_TOKEN;
}

export function classifyRequest(request, env, worker) {
  const url = new URL(request.url);
  const path = url.pathname;
  const method = request.method;

  const privilegedRoutes = worker === "slow"
    ? [
        ["POST", "/internal/run"],
        ["POST", "/publish-hash"],
        ["POST", "/_sweep"],
        ["GET", "/_correlation"],
      ]
    : [
        ["POST", "/internal/run"],
      ];

  const privileged = privilegedRoutes.some(
    ([m, p]) => m === method && p === path
  );

  const snapshot =
    worker === "slow" &&
    path === "/_correlation" &&
    url.searchParams.get("snapshot") === "1";

  const needsWrite =
    privileged &&
    (path !== "/_correlation" || snapshot);

  return {
    authorized: authorized(request, env),
    needsWrite,
    privileged,
    snapshot,
  };
}

export function readonlyKV(kv) {
  return new Proxy(kv, {
    get(target, property) {
      if (property === "put" || property === "delete") {
        return async () => {
          throw new Error("READ_ONLY_KV_MUTATION_BLOCKED");
        };
      }

      const value = Reflect.get(target, property, target);

      return typeof value === "function"
        ? value.bind(target)
        : value;
    },
  });
}
