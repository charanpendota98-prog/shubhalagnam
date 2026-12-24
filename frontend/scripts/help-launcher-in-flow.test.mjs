// The Help launcher must sit in its reserved slot, not float over the page.
//
// SupportBot already reserves an in-flow slot above the footer so nothing shifts when
// the config answer arrives, and its own comment states the rule: "Nothing that opens
// help may cover the page it is helping with." The button was nevertheless left
// `position: fixed`, so the slot reserved space the launcher never used while the pill
// floated over whatever scrolled under the bottom-right corner. Measured on 8332ab92:
// 1,419px^2 over the max-height select on the home search card at 1280x900, and
// 2,803px^2 over the contents index on /privacy at 390x844. These checks keep the
// launcher in flow, because a reserved slot and a fixed pill cannot both be right.
//
// The open chat panel is a full-screen overlay and stays fixed on purpose; that is the
// one fixed layer here and it covers the page only while the member is using it.
import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import path from "node:path";
import {fileURLToPath} from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "..");
const bot = readFileSync(path.join(root, "src/components/SupportBot.tsx"), "utf8");

/** The launcher block: from its aria-label to the closing tag of that button. */
function launcher() {
  const start = bot.indexOf('aria-label={te ? "హెల్ప్ chat తెరవండి"');
  assert.notEqual(start, -1, "the launcher button should still be there");
  const end = bot.indexOf("</button>", start);
  assert.notEqual(end, -1, "the launcher button should close");
  return bot.slice(start, end);
}

test("the launcher is not fixed, so it cannot cover the page it helps with", () => {
  assert.doesNotMatch(launcher(), /\bfixed\b/, "no fixed class belongs on the launcher");
  assert.doesNotMatch(launcher(), /z-\[65\]/, "the launcher should not need a stacking layer above the page");
});

test("the launcher is positioned by its reserved slot, not by viewport offsets", () => {
  assert.doesNotMatch(launcher(), /bottom:\s*"calc\(var\(--bottom-nav-h/, "a viewport offset means the pill is floating again");
  assert.doesNotMatch(launcher(), /right:\s*"1rem"/, "a viewport offset means the pill is floating again");
});

test("the reserved slot keeps the launcher at the right edge in flow", () => {
  assert.match(bot, /data-support-bot-slot/, "the slot must stay in the first paint");
  assert.match(bot, /max-w-6xl[^"]*justify-end/, "the in-flow launcher should keep the corner placement it had");
});

test("help is reachable from the menu on every route, as the first item", () => {
  const header = readFileSync(path.join(root, "src/components/SiteHeader.tsx"), "utf8");
  assert.match(header, /href="\/help"/, "the header must carry a Help destination");
  const panel = header.indexOf("mobile-menu__panel");
  assert.notEqual(panel, -1, "the mobile menu panel should still be there");
  const helpAt = header.indexOf('href="/help"', panel);
  const accountAt = header.indexOf("sessionOk ? \"/me\" : \"/login\"", panel);
  assert.ok(helpAt !== -1 && accountAt !== -1 && helpAt < accountAt,
    "Help is the first thing in the menu, above the account row");
  assert.match(header, /"\/help": HelpCircle/, "the Help entry uses the icon map like every other destination");
});

test("the open chat panel is still a fixed overlay", () => {
  assert.match(bot, /fixed inset-0 z-\[80\]/, "the chat panel covers the page only while it is open");
});
