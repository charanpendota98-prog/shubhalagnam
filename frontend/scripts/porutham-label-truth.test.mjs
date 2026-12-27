import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

/**
 * The jathakam page sent a member to a menu that does not exist. The site's menu calls /me
 * "Account" / "ఖాతా" (SiteHeader.tsx NAV_MORE), and the jathakam page told a member without a
 * profile ID to "open this page from My profile", while its button back to /me said "Manage
 * this from My profile". Two of the four strings carried the English name inside the Telugu
 * sentence, so a Telugu reader was told to look for an English label the menu never shows.
 *
 * The destination was right in both: /me is the Account page, and the Jathakam tab there is
 * what links to this page (me/page-client.tsx). So the fix is the name, not the route.
 *
 * No general guard was written. The rule this pins is narrow on purpose: the jathakam page is
 * the only member copy that named this destination by a name the menu does not carry, and a
 * site-wide "must be a menu label" check would fire on correct copy such as "your account",
 * "profile page" and the "నా ప్రొఫైల్ సవరించండి" button.
 */
const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, "..", "src", "app", "(telugu)", "porutham", "page-client.tsx"), "utf8");
const me = readFileSync(join(here, "..", "src", "app", "(telugu)", "me", "page-client.tsx"), "utf8");
const menu = readFileSync(join(here, "..", "src", "components", "SiteHeader.tsx"), "utf8");

test("no jathakam sentence names the account page by a label the menu does not have", () => {
  assert.match(menu, /\{ href: "\/me", en: "Account", te: "ఖాతా" \}/,
    "precondition: the menu label for /me is Account / ఖాతా");
  assert.match(me, /\["jathakam", "Jathakam", "జాతకం"\]/,
    "precondition: the Account page has a tab labelled Jathakam / జాతకం");
  assert.match(me, /href="\/porutham"/,
    "precondition: the Jathakam tab is what links to this page");

  assert.doesNotMatch(src, /My profile/,
    "a jathakam sentence still names My profile, which no menu shows");
  assert.match(src, /open this page from the Jathakam tab on the Account page/,
    "the no-ID sentence must name the tab and the page the menu shows");
  assert.match(src, /ఖాతా పేజీలోని జాతకం ట్యాబ్ నుంచి ఈ పేజీని తెరవండి/,
    "the Telugu no-ID sentence must name the same tab and page");
  assert.match(src, /account: "Manage this on the Account page"/,
    "the button back to /me must name the menu label");
  assert.match(src, /account: "ఖాతా పేజీలో నిర్వహించండి"/,
    "the Telugu button back to /me must name the menu label");
});
