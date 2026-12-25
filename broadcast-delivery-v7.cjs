"use strict";

const fs = require("node:fs");
const path = require("node:path");

const CONFIG_PATH = path.join(
  __dirname, "config/broadcast-v7.json"
);

function loadConfig() {
  const config = JSON.parse(
    fs.readFileSync(CONFIG_PATH, "utf8")
  );

  if (
    config.schema !== "volatiai.broadcast.v7" ||
    !Number.isFinite(Date.parse(config.migration_cutoff))
  ) {
    throw new Error("Invalid broadcast v7 configuration");
  }

  return config;
}

function eventId(event) {
  return event.signature ||
    `${event.worker}:${event.summary}`;
}

function eventTimestamp(event) {
  const raw = event.timestamp ||
    event.ts ||
    event.observed_at ||
    event.created_at ||
    event.date;

  if (typeof raw !== "string") return null;

  const parsed = Date.parse(raw);

  return Number.isFinite(parsed) ? parsed : null;
}

function eligible(event, config, now = Date.now()) {
  const timestamp = eventTimestamp(event);

  if (timestamp === null) return false;

  const cutoff = Date.parse(config.migration_cutoff);
  const maxAge = config.max_event_age_hours * 3600000;

  return (
    timestamp >= cutoff &&
    timestamp <= now &&
    now - timestamp <= maxAge
  );
}

function pendingEvents(events, state, platform, config, now) {
  const delivered = state.delivered?.[platform] || {};

  return events.filter(event =>
    eligible(event, config, now) &&
    !delivered[eventId(event)]
  );
}

function acknowledge(state, platform, events, receipt, now) {
  if (!state.delivered) state.delivered = {};
  if (!state.delivered[platform]) {
    state.delivered[platform] = {};
  }

  for (const event of events) {
    state.delivered[platform][eventId(event)] = {
      acknowledged_at: new Date(now).toISOString(),
      receipt
    };
  }
}

function saveAtomic(file, state) {
  const directory = path.dirname(file);
  fs.mkdirSync(directory, { recursive: true });

  const temporary = `${file}.${process.pid}.tmp`;

  try {
    fs.writeFileSync(
      temporary,
      JSON.stringify(state, null, 2) + "\n",
      { flag: "wx" }
    );

    fs.renameSync(temporary, file);
  } catch (error) {
    try {
      fs.unlinkSync(temporary);
    } catch (_) {}

    throw error;
  }
}

async function deliver({
  events,
  state,
  platform,
  sender,
  config,
  stateFile,
  now = Date.now()
}) {
  const pending = pendingEvents(
    events, state, platform, config, now
  );

  if (!pending.length) {
    return { status: "empty", count: 0 };
  }

  const receipt = await sender(pending);

  if (receipt === "skipped") {
    return { status: "skipped", count: 0 };
  }

  if (
    !receipt ||
    receipt.ok !== true
  ) {
    throw new Error(
      `${platform}: invalid delivery acknowledgment`
    );
  }

  if (
    platform === "telegram" &&
    !Number.isInteger(receipt.message_id)
  ) {
    throw new Error(
      "Telegram acknowledgment missing message_id"
    );
  }

  acknowledge(
    state, platform, pending, receipt, now
  );

  saveAtomic(stateFile, state);

  return {
    status: "acknowledged",
    count: pending.length
  };
}

module.exports = {
  loadConfig,
  eventId,
  eventTimestamp,
  eligible,
  pendingEvents,
  acknowledge,
  saveAtomic,
  deliver
};
