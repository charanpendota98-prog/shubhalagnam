// The VM-local phone-verification watcher: every way it can read must produce a
// line, and a failed read must never look green.
//
// The monitor runs on the box and reads the local admin health endpoint, because
// the admin key must not live in a repository secret. The decision is pure so it
// can be tested here without a VM, a key or a network.
import assert from "node:assert/strict";
import test from "node:test";

import { decideFromResponse } from "../../scripts/phone-verify-watch.mjs";

const healthy = {
  phone_verification: { capability: "on", ready: ["sms"], alert: { fire: false, line: "" } },
};
const loud = {
  phone_verification: { capability: "on", ready: [], alert: { fire: true, line: "phone verification is on and no configured channel can send" } },
};
const off = { phone_verification: { capability: "off", ready: [], alert: { fire: false, line: "" } } };

test("a healthy read is green and names what is ready", () => {
  const out = decideFromResponse({ status: 200, body: healthy });
  assert.equal(out.line, "success");
  assert.equal(out.exit, 0);
  assert.match(out.message, /ready=sms/);
});

test("capability off is green, because nothing can be attempted", () => {
  const out = decideFromResponse({ status: 200, body: off });
  assert.equal(out.line, "success");
  assert.equal(out.exit, 0);
});

test("the hard line is a failure and carries the app's own reason", () => {
  const out = decideFromResponse({ status: 200, body: loud });
  assert.equal(out.line, "fail");
  assert.equal(out.exit, 1);
  assert.match(out.message, /no configured channel can send/);
});

test("a failed read is unknown, never green", () => {
  for (const input of [
    { error: "TimeoutError" },
    { status: 401, body: "" },
    { status: 403, body: "" },
    { status: 502, body: "<html>" },
    { status: 200, body: "not json" },
    { status: 200, body: {} },
    { status: 200, body: { phone_verification: "nonsense" } },
  ]) {
    const out = decideFromResponse(input);
    assert.equal(out.line, "unknown", JSON.stringify(input));
    assert.equal(out.exit, 2, JSON.stringify(input));
  }
});

test("a JSON string body is parsed, because the endpoint is read as text first", () => {
  const out = decideFromResponse({ status: 200, body: JSON.stringify(healthy) });
  assert.equal(out.line, "success");
});
