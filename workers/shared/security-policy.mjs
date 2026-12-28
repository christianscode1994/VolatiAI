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

  let operation = "public_read";

  if (method === "POST" && path === "/internal/run") {
    operation = "shard_run";
  }

  if (worker === "slow") {
    if (method === "POST" && path === "/publish-hash") {
      operation = "publish_hash";
    }

    if (method === "POST" && path === "/_sweep") {
      operation = "manual_sweep";
    }

    if (
      method === "GET" &&
      path === "/_correlation" &&
      url.searchParams.get("snapshot") === "1"
    ) {
      operation = "correlation_snapshot";
    }
  }

  const writeOperations = new Set([
    "shard_run",
    "publish_hash",
    "manual_sweep",
    "correlation_snapshot",
  ]);

  const authenticated = authorized(request, env);
  const canWrite = authenticated && writeOperations.has(operation);

  return {
    operation,
    authenticated,
    canWrite,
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
