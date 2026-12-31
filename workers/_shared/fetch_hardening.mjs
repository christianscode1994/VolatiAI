/**
 * Shared fetch/KV hardening for Cloudflare Workers.
 * Four concerns: timeout, in-memory circuit breaker, in-memory retry cap,
 * KV-backed per-sector write rate limiter.
 */

export async function withTimeout(fetchFn, timeoutMs = 5000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetchFn(controller.signal);
    return { ok: true, response };
  } catch (err) {
    if (err && err.name === "AbortError") {
      return { ok: false, reason: "timeout", timeoutMs };
    }
    throw err;
  } finally {
    clearTimeout(timer);
  }
}

export class CircuitBreaker {
  constructor({ threshold = 3 } = {}) {
    this.threshold = threshold;
    this.failures = new Map();
  }
  isOpen(source) {
    return (this.failures.get(source) || 0) >= this.threshold;
  }
  recordFailure(source) {
    this.failures.set(source, (this.failures.get(source) || 0) + 1);
  }
  recordSuccess(source) {
    this.failures.delete(source);
  }
}

export class RetryBudget {
  constructor({ maxPerSource = 3 } = {}) {
    this.max = maxPerSource;
    this.used = new Map();
  }
  canRetry(source) {
    return (this.used.get(source) || 0) < this.max;
  }
  consume(source) {
    this.used.set(source, (this.used.get(source) || 0) + 1);
  }
}

export class WriteRateLimiter {
  constructor(env, { cooldownMs = 10 * 60 * 1000 } = {}) {
    if (!env || !env.KV) throw new Error("WriteRateLimiter requires env.KV");
    this.KV = env.KV;
    this.cooldownMs = cooldownMs;
    this.stats = { allowed: 0, skipped: 0 };
  }

  async canWrite(sector, { force = false } = {}) {
    if (force) return { allowed: true, reason: "forced" };
    const key = `${sector}__last_write`;
    const raw = await this.KV.get(key);
    if (!raw) return { allowed: true, reason: "first" };
    const last = Number(raw);
    if (!Number.isFinite(last)) return { allowed: true, reason: "corrupt" };
    const elapsed = Date.now() - last;
    if (elapsed >= this.cooldownMs) return { allowed: true, reason: "cooldown_elapsed" };
    return {
      allowed: false,
      reason: "cooldown",
      remaining_ms: this.cooldownMs - elapsed,
    };
  }

  async recordWrite(sector) {
    const key = `${sector}__last_write`;
    const ttlSec = Math.max(60, Math.ceil(this.cooldownMs / 1000) * 2);
    await this.KV.put(key, String(Date.now()), { expirationTtl: ttlSec });
    this.stats.allowed += 1;
  }

  recordSkip() {
    this.stats.skipped += 1;
  }

  statsSnapshot() {
    return { ...this.stats };
  }
}
