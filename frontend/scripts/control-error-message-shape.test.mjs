import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

/**
 * A console refusal is read by a person who is mid-action, and the sentence is the whole
 * product on a safety screen. Most refusals in this backend answer with an object body
 * `{reason, message_en, message_te}`, so `new Error(d.detail)` builds an Error whose
 * message is the string "[object Object]" and the operator learns nothing.
 *
 * Measured before this test: clearing a hold that was not on hold answered 409 with that
 * object, and the console showed "[object Object]" instead of "This profile is not on a
 * site-team hold, so there is nothing to clear."
 */

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.join(here, "..");
const consoleDirs = [
  path.join(root, "src", "components", "control"),
  path.join(root, "src", "app", "(telugu)", "control"),
];

function tsxFiles(dir) {
  if (!fs.existsSync(dir)) return [];
  const out = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) out.push(...tsxFiles(full));
    else if (entry.name.endsWith(".tsx") || entry.name.endsWith(".ts")) out.push(full);
  }
  return out;
}

const RAW_PAYLOAD_THROW = /new Error\([^)]*\.(detail|message_en|message_te|message_telugu|reason)\b/;

test("no console surface throws a raw error payload into an Error message", () => {
  const offenders = [];
  for (const file of consoleDirs.flatMap(tsxFiles)) {
    const lines = fs.readFileSync(file, "utf8").split("\n");
    lines.forEach((line, index) => {
      if (RAW_PAYLOAD_THROW.test(line)) {
        offenders.push(`${path.relative(root, file)}:${index + 1}: ${line.trim()}`);
      }
    });
  }
  assert.deepEqual(offenders, [], "route these through apiDisplayMessage:\n" + offenders.join("\n"));
});

test("clearing a hold shows the server's sentence, not [object Object]", () => {
  const dashboard = fs.readFileSync(
    path.join(root, "src", "components", "control", "Dashboard.tsx"),
    "utf8",
  );
  const start = dashboard.indexOf("async function releaseHold");
  assert.ok(start > -1, "releaseHold is gone; this test pins the path that answers NOT_ON_HOLD");
  const body = dashboard.slice(start, dashboard.indexOf("\n  async function ", start + 10));
  assert.match(body, /action: "release_hold"/);
  assert.match(body, /apiDisplayMessage\(/);
  assert.doesNotMatch(body, /new Error\(d\./);
});

test("every console action that reports a refusal goes through apiDisplayMessage", () => {
  const dashboard = fs.readFileSync(
    path.join(root, "src", "components", "control", "Dashboard.tsx"),
    "utf8",
  );
  const uses = dashboard.match(/apiDisplayMessage\(/g) || [];
  // Thirteen refusal paths in this screen used to read `d.detail` directly. If that count
  // drops, something went back to interpolating the payload.
  assert.ok(uses.length >= 13, `expected at least 13 apiDisplayMessage uses, found ${uses.length}`);
});

test("apiDisplayMessage still unwraps an object-shaped detail", () => {
  const api = fs.readFileSync(path.join(root, "src", "lib", "api.ts"), "utf8");
  const fn = api.slice(api.indexOf("export function apiDisplayMessage"));
  const body = fn.slice(0, fn.indexOf("\nexport "));
  assert.match(body, /typeof candidate === "object"/);
  assert.match(body, /localized\.message_en/);
  assert.match(body, /localized\.message_te/);
});
