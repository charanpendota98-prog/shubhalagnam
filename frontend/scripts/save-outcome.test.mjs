import assert from "node:assert/strict";
import test from "node:test";

import { runSave, TIMED_OUT, SAVE_TIMEOUT_MS } from "../src/lib/save-outcome.mjs";

/**
 * Guard: the panel's save always reaches a terminal state, and never claims an
 * outcome it did not check.
 *
 * The defect this replaces: onSave was awaited with no try, no catch and no
 * timeout, so a rejection left the state at "saving" - a disabled button and no
 * message, forever. These tests run in milliseconds because the wait is
 * injected, not slept through.
 */

/** A timer we fire by hand, so a 20-second wait costs nothing. */
function manualTimers() {
  let pending = null;
  return {
    setTimer: (fn) => {
      pending = fn;
      return 1;
    },
    clearTimer: () => {
      pending = null;
    },
    fire: () => {
      const fn = pending;
      pending = null;
      if (fn) fn();
    },
    get armed() {
      return pending !== null;
    },
  };
}

/** A promise that never settles, which is the case a try/catch cannot fix. */
const never = () => new Promise(() => {});

test("a rejection is a failure, not a hang", async () => {
  const t = manualTimers();
  const outcome = await runSave({
    onSave: async () => {
      throw new Error("network died");
    },
    ...t,
  });
  assert.equal(outcome, "failed");
});

test("a synchronous throw is a failure too", async () => {
  const outcome = await runSave({
    onSave: () => {
      throw new Error("boom");
    },
  });
  assert.equal(outcome, "failed");
});

test("a resolve of false is a failure", async () => {
  const outcome = await runSave({ onSave: async () => false });
  assert.equal(outcome, "failed");
});

test("a resolve of true is a save", async () => {
  const outcome = await runSave({ onSave: async () => true });
  assert.equal(outcome, "saved");
});

test("no onSave at all is a failure, never a save", async () => {
  const outcome = await runSave({});
  assert.equal(outcome, "failed");
});

test("a save that never settles is unconfirmed, not saved and not failed", async () => {
  const t = manualTimers();
  const pending = runSave({ onSave: never, verifySaved: async () => false, ...t });
  await Promise.resolve();
  t.fire();
  assert.equal(await pending, "unconfirmed");
});

test("a save that never settles, whose values are on the server, is saved", async () => {
  const t = manualTimers();
  const pending = runSave({ onSave: never, verifySaved: async () => true, ...t });
  await Promise.resolve();
  t.fire();
  assert.equal(await pending, "saved");
});

test("a read-back that throws is unconfirmed, not a claim either way", async () => {
  const t = manualTimers();
  const pending = runSave({
    onSave: never,
    verifySaved: async () => {
      throw new Error("read failed");
    },
    ...t,
  });
  await Promise.resolve();
  t.fire();
  assert.equal(await pending, "unconfirmed");
});

test("a save that never settles and cannot be read back is unconfirmed", async () => {
  const t = manualTimers();
  const pending = runSave({ onSave: never, ...t });
  await Promise.resolve();
  t.fire();
  assert.equal(await pending, "unconfirmed");
});

test("the wait is cleared when the save answers first, so nothing fires later", async () => {
  const t = manualTimers();
  const outcome = await runSave({ onSave: async () => true, ...t });
  assert.equal(outcome, "saved");
  assert.equal(t.armed, false, "the timeout must not be left armed after a terminal answer");
});

test("the default wait is twenty seconds and the timeout is a symbol, not a truthy accident", () => {
  assert.equal(SAVE_TIMEOUT_MS, 20000);
  assert.equal(typeof TIMED_OUT, "symbol");
});
