import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

/**
 * Guard: a WhatsApp claim lives behind a gate, and the gate has two states.
 *
 * The WhatsApp bridge has never been paired, so the site was promising delivery on
 * a channel that does not exist. The sentences moved into src/lib/channel-status.ts,
 * where every one of them takes `configured` and returns different copy for each
 * state. This reads that module and asserts the shape of both states, because a
 * browser test can only see the one the build baked in.
 *
 * It also asserts the sentences are gone from the pages themselves. A page that
 * still carries the literal string can render it again the day someone refactors
 * the call away.
 */

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "..");
const module_ = fs.readFileSync(path.join(root, "src/lib/channel-status.ts"), "utf8");

const GATED = [
  ["savedSearchAlertLine", "Alerts are sent over WhatsApp", "Alerts are not being sent yet."],
  ["footerChannelLabels", "configured WhatsApp", "Telegram"],
  ["termsServicePhrase", "WhatsApp sharing service", "profiles + channels service"],
  ["termsPromotionPhrase", "channels/WhatsApp", "our channels"],
];

test("every WhatsApp claim lives in the gated module", () => {
  for (const [fn, configuredText] of GATED) {
    assert.ok(module_.includes(fn), `${fn} is missing from channel-status.ts`);
    assert.ok(module_.includes(configuredText), `${fn} no longer returns its configured sentence`);
  }
});

test("every gated function takes the configured flag", () => {
  for (const [fn] of GATED) {
    const body = module_.slice(module_.indexOf(`export function ${fn}`));
    const signature = body.slice(0, body.indexOf(")"));
    assert.match(signature, /configured/, `${fn} does not take a configured argument`);
  }
});

test("the unconfigured state promises nothing", () => {
  for (const [fn, , unconfiguredText] of GATED) {
    assert.ok(module_.includes(unconfiguredText), `${fn} has no unconfigured sentence`);
    assert.ok(
      !/WhatsApp/.test(unconfiguredText),
      `${fn}'s unconfigured sentence still names WhatsApp: ${unconfiguredText}`,
    );
  }
});

test("no page carries the literal claim outside the module", () => {
  const pages = [
    "src/components/SiteFooter.tsx",
    "src/components/SavedSearchWorkspace.tsx",
    "src/app/(telugu)/terms/page-client.tsx",
  ];
  for (const rel of pages) {
    const source = fs.readFileSync(path.join(root, rel), "utf8");
    for (const [, configuredText] of GATED) {
      assert.ok(
        !source.includes(configuredText),
        `${rel} still carries "${configuredText}" instead of calling the gate`,
      );
    }
  }
});
