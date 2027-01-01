// The Help launcher must sit in the header's control row, not float over the page.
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
// The launcher moved out of SupportBot into the header's control row on 2026-12-24, so the
// lookup follows the button rather than the file it used to live in: a guard that pins a
// filename fails on correct code, and a check that fails on correct pages teaches people to
// ignore checks. Every rule below is unchanged; only the place it is read from moved.
const header = readFileSync(path.join(root, "src/components/SiteHeader.tsx"), "utf8");

/** The launcher block: from its aria-label to the closing tag of that button. */
function launcher() {
  const start = header.indexOf('aria-label={te ? "హెల్ప్ chat తెరవండి"');
  assert.notEqual(start, -1, "the launcher button should still be there");
  const end = header.indexOf("</button>", start);
  assert.notEqual(end, -1, "the launcher button should close");
  return header.slice(start, end);
}

test("the launcher is not fixed, so it cannot cover the page it helps with", () => {
  assert.doesNotMatch(launcher(), /\bfixed\b/, "no fixed class belongs on the launcher");
  assert.doesNotMatch(launcher(), /z-\[65\]/, "the launcher should not need a stacking layer above the page");
});

test("the launcher is positioned by its reserved slot, not by viewport offsets", () => {
  assert.doesNotMatch(launcher(), /bottom:\s*"calc\(var\(--bottom-nav-h/, "a viewport offset means the pill is floating again");
  assert.doesNotMatch(launcher(), /right:\s*"1rem"/, "a viewport offset means the pill is floating again");
});

test("the launcher sits in the header's control row, beside the language toggle", () => {
  // The slot stays: it still holds the footer's clearance over the fixed bottom nav.
  assert.match(bot, /data-support-bot-slot/, "the slot must stay in the first paint");
  const actionsAt = header.indexOf('className="header-actions');
  assert.notEqual(actionsAt, -1, "the header must still have its actions row");
  const langAt = header.indexOf("<LangToggle", actionsAt);
  assert.notEqual(langAt, -1, "the language toggle must still be in that row");
  assert.ok(
    header.slice(actionsAt, langAt).includes('aria-label={te ? "హెల్ప్ chat తెరవండి"'),
    "the launcher must render inside .header-actions, before the language toggle",
  );
  // And it is reachable without scrolling because the header row is the first thing painted.
  assert.doesNotMatch(launcher(), /\bfixed\b|z-\[\d+\]/, "the launcher is in flow in the header row");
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
