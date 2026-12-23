import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

/**
 * A refusal is read by a person who is mid-action, and the sentence is the whole product
 * when the action was a safety one. Most refusals in this backend answer with an object
 * body `{reason, message_en, message_te}`, so `new Error(d.detail)` builds an Error whose
 * message is the string "[object Object]" and the reader learns nothing.
 *
 * Measured before the console fix: clearing a hold that was not on hold answered 409 with
 * that object, and the console showed "[object Object]" instead of "This profile is not on
 * a site-team hold, so there is nothing to clear."
 *
 * The rule is now one rule for the whole app: a screen that shows a refusal routes the
 * payload through apiDisplayMessage, which unwraps a nested object and picks the field for
 * the language the reader is using.
 */

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.join(here, "..");
const src = path.join(root, "src");

function sourceFiles(dir) {
  if (!fs.existsSync(dir)) return [];
  const out = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) out.push(...sourceFiles(full));
    else if (entry.name.endsWith(".tsx") || entry.name.endsWith(".ts")) out.push(full);
  }
  return out;
}

// A payload field interpolated straight into an Error message: the [object Object] shape.
const RAW_PAYLOAD_THROW = /new Error\([^)]*\.(detail|message_en|message_te|message_telugu|reason)\b/;

test("no screen throws a raw error payload into an Error message", () => {
  const offenders = [];
  for (const file of sourceFiles(src)) {
    const lines = fs.readFileSync(file, "utf8").split("\n");
    lines.forEach((line, index) => {
      if (RAW_PAYLOAD_THROW.test(line)) {
        offenders.push(`${path.relative(root, file)}:${index + 1}: ${line.trim()}`);
      }
    });
  }
  assert.deepEqual(offenders, [], "route these through apiDisplayMessage:\n" + offenders.join("\n"));
});

test("the screens that showed a refusal keep going through apiDisplayMessage", () => {
  const pinned = [
    "src/components/control/Dashboard.tsx",
    "src/app/(telugu)/events/page-client.tsx",
    "src/app/(telugu)/me/privacy/page-client.tsx",
    "src/app/(telugu)/status/page-client.tsx",
    "src/app/(telugu)/vendors/kit/kit-client.tsx",
    "src/components/NotificationPrefs.tsx",
  ];
  for (const rel of pinned) {
    const text = fs.readFileSync(path.join(root, rel), "utf8");
    assert.match(text, /import \{[^}]*apiDisplayMessage[^}]*\} from "@\/lib\/api"/, `${rel} lost the import`);
    assert.match(text, /apiDisplayMessage\(/, `${rel} stopped routing its refusals`);
  }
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
