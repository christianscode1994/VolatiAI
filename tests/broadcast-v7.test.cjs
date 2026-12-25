"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const {
  loadConfig,
  eligible,
  pendingEvents,
  deliver
} = require("../broadcast-delivery-v7.cjs");

const config = loadConfig();
const now = Date.parse("2026-12-25T12:00:00Z");

const oldEvent = {
  signature: "old",
  timestamp: "2026-11-19T15:03:20Z"
};

const freshEvent = {
  signature: "fresh",
  timestamp: "2026-12-25T11:00:00Z"
};

function temporaryState() {
  const dir = fs.mkdtempSync(
    path.join(os.tmpdir(), "volatiai-v7-")
  );

  return {
    dir,
    file: path.join(dir, "state.json"),
    state: { delivered: {} }
  };
}

test("old events are excluded", () => {
  assert.equal(
    eligible(oldEvent, config, now),
    false
  );
});

test("fresh events are eligible", () => {
  assert.equal(
    eligible(freshEvent, config, now),
    true
  );
});

test("Telegram failure does not erase Discord success", async () => {
  const ctx = temporaryState();

  try {
    await deliver({
      events: [freshEvent],
      state: ctx.state,
      platform: "discord",
      sender: async () => ({ ok: true }),
      config,
      stateFile: ctx.file,
      now
    });

    await assert.rejects(
      deliver({
        events: [freshEvent],
        state: ctx.state,
        platform: "telegram",
        sender: async () => {
          throw new Error("Telegram unavailable");
        },
        config,
        stateFile: ctx.file,
        now
      })
    );

    assert.ok(ctx.state.delivered.discord.fresh);
    assert.equal(
      ctx.state.delivered.telegram?.fresh,
      undefined
    );

  } finally {
    fs.rmSync(ctx.dir, { recursive: true, force: true });
  }
});

test("Telegram success stores message ID", async () => {
  const ctx = temporaryState();

  try {
    await deliver({
      events: [freshEvent],
      state: ctx.state,
      platform: "telegram",
      sender: async () => ({
        ok: true,
        message_id: 12345
      }),
      config,
      stateFile: ctx.file,
      now
    });

    assert.equal(
      ctx.state.delivered.telegram.fresh
        .receipt.message_id,
      12345
    );

  } finally {
    fs.rmSync(ctx.dir, { recursive: true, force: true });
  }
});

test("second run does not resend", async () => {
  const ctx = temporaryState();
  let calls = 0;

  try {
    const options = {
      events: [freshEvent],
      state: ctx.state,
      platform: "telegram",
      sender: async () => {
        calls++;
        return { ok: true, message_id: 7 };
      },
      config,
      stateFile: ctx.file,
      now
    };

    await deliver(options);
    await deliver(options);

    assert.equal(calls, 1);

  } finally {
    fs.rmSync(ctx.dir, { recursive: true, force: true });
  }
});

test("state persistence failure is fatal", async () => {
  const ctx = temporaryState();

  try {
    await assert.rejects(
      deliver({
        events: [freshEvent],
        state: ctx.state,
        platform: "telegram",
        sender: async () => ({
          ok: true,
          message_id: 9
        }),
        config,
        stateFile: ctx.dir,
        now
      })
    );

  } finally {
    fs.rmSync(ctx.dir, { recursive: true, force: true });
  }
});
