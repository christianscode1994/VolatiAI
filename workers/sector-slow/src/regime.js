// VolatiAI regime state machine. KV-backed, cron-write-only.
// Severity vocabulary from live /signal: alert, warn, critical, info, notice.
export const REGIME_SCHEMA = "volatiai.regime.v1";
export const REGIME_STATES = ["low", "normal", "elevated", "high", "transitioning"];

const SEVERITY_TO_STATE = {
  critical: "high",
  alert:    "high",
  warn:     "elevated",
  notice:   "elevated",
  info:     "normal",
  normal:   "normal",
};

const DEFAULT = {
  schema: REGIME_SCHEMA,
  state: "normal",
  since: 0,
  confidence: 0.5,
  trend: "flat",
  previous_state: null,
  previous_since: null,
  transition_count_24h: 0,
  last_transition_signal_id: null,
  updated_at: 0,
};

export function stateForSeverity(severity) {
  if (!severity) return "normal";
  return SEVERITY_TO_STATE[String(severity).toLowerCase()] || "normal";
}

export function computeTrend(history) {
  if (!history || history.length < 4) return "flat";
  const recent = history.slice(-3).map(h => h.v).filter(x => typeof x === "number");
  const older  = history.slice(-7, -3).map(h => h.v).filter(x => typeof x === "number");
  if (!recent.length || !older.length) return "flat";
  const rAvg = recent.reduce((a, b) => a + b, 0) / recent.length;
  const oAvg = older.reduce((a, b) => a + b, 0) / older.length;
  if (oAvg === 0) return "flat";
  const pct = (rAvg - oAvg) / Math.abs(oAvg) * 100;
  if (pct >  5) return "rising_strong";
  if (pct < -5) return "falling_strong";
  if (pct >  2) return "rising";
  if (pct < -2) return "falling";
  return "flat";
}

export function computeRegime(envelope, history) {
  const severity = envelope?.severity;
  let state = stateForSeverity(severity);
  const trend = computeTrend(history);
  if (state === "normal" && trend === "rising_strong")  state = "transitioning";
  if (state === "normal" && trend === "falling_strong") state = "low";
  const confidence =
    severity === "critical" ? 0.95 :
    severity === "alert"    ? 0.85 :
    severity === "warn"     ? 0.75 :
    state === "transitioning" ? 0.6 : 0.5;
  return { state, confidence, trend };
}

export async function updateRegime(sector, envelope, history, env, nowMs) {
  const key = `${sector}_regime`;
  let prev = DEFAULT;
  try {
    const raw = await env.SECTOR_KV.get(key);
    if (raw) prev = { ...DEFAULT, ...JSON.parse(raw) };
  } catch (e) { /* missing or corrupt */ }

  const next = computeRegime(envelope, history);
  const transitioned = next.state !== prev.state;
  const rollWindow = nowMs - (prev.since || 0) <= 24 * 3600 * 1000;
  const transitions24h = transitioned
    ? (rollWindow ? (prev.transition_count_24h + 1) : 1)
    : prev.transition_count_24h;

  const record = {
    ...DEFAULT,
    schema: REGIME_SCHEMA,
    state: next.state,
    since: transitioned ? nowMs : (prev.since || nowMs),
    confidence: next.confidence,
    trend: next.trend,
    previous_state: transitioned ? prev.state : prev.previous_state,
    previous_since: transitioned ? (prev.since || null) : prev.previous_since,
    transition_count_24h: transitions24h,
    last_transition_signal_id: transitioned
      ? (envelope?.signal_id || `${sector}-${nowMs}`)
      : prev.last_transition_signal_id,
    updated_at: nowMs,
  };

  const needsWrite =
    transitioned ||
    record.confidence !== prev.confidence ||
    record.trend !== prev.trend ||
    !prev.since ||
    record.transition_count_24h !== prev.transition_count_24h;

  if (needsWrite) {
    try {
      await env.SECTOR_KV.put(key, JSON.stringify(record), { expirationTtl: 86400 * 90 });
    } catch (e) {
      return { written: false, error: String(e).slice(0, 120), transitioned, record };
    }
  }
  return { written: needsWrite, transitioned, record };
}

export async function readRegime(sector, env) {
  try {
    const raw = await env.SECTOR_KV.get(`${sector}_regime`);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}
