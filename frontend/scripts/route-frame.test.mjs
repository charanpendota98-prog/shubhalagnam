import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { ALLOWED_ENGLISH } from "./i18n-audit.mjs";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const frame = fs.readFileSync(path.join(ROOT, "src/components/RouteFrame.tsx"), "utf8");
const layout = fs.readFileSync(path.join(ROOT, "src/components/StaticLocaleShell.tsx"), "utf8");
const search = fs.readFileSync(path.join(ROOT, "src/app/(telugu)/search/page-client.tsx"), "utf8");
const css = fs.readFileSync(path.join(ROOT, "src/app/globals.css"), "utf8");

test("every route receives the shared route frame from the root layout", () => {
  assert.match(layout, /import RouteFrame from "@\/components\/RouteFrame"/);
  assert.match(layout, /<RouteFrame>\{children\}<\/RouteFrame>/);
  assert.match(frame, /useBasePathname\(\)/);
  assert.match(frame, /data-route=/);
});

test("core workspaces have explicit bilingual context metadata", () => {
  for (const key of ["/register", "/matches", "/requests", "/porutham", "/safety", "/vendors", "/pricing"]) {
    assert.match(frame, new RegExp(`"${key.replace("/", "\\/")}":`), `${key} needs route context`);
  }
  assert.match(frame, /No star-only score, invented chart, or marriage verdict/);
  assert.match(frame, /నక్షత్రం మాత్రమే చూసి ఇచ్చే మార్కు లేదు, ఊహించిన జాతక చిత్రం లేదా వివాహ తీర్పు లేదు/);
});

test("the default Telugu route context carries no English outside the allow-list", () => {
  // The fallback context lands on routes that declare none of their own (/about,
  // for one). Everyday English is allowed inside Telugu copy only when
  // scripts/i18n-audit.mjs lists it: "workspace" and "owner-controlled" were not
  // listed, "privacy" is.
  const block = frame.slice(frame.indexOf("const DEFAULT_META"), frame.indexOf("const ROUTES"));
  for (const field of ["labelTe", "noteTe"]) {
    const value = (block.match(new RegExp(`${field}: "([^"]+)"`)) || [])[1] || "";
    assert.ok(value, `default ${field} must exist`);
    const outside = (value.match(/[A-Za-z][A-Za-z'-]*/g) || []).filter((w) => !ALLOWED_ENGLISH.has(w.toLowerCase()));
    assert.deepEqual(outside, [], `default ${field} carries English outside the allow-list: ${outside.join(", ")}`);
  }
});

test("every visitor route that is not a member workspace declares its own context", () => {
  // The fallback context says "Member workspace", which is true of a member's own
  // area and false of a public page. /about got its own entry on 15 December; the
  // rest of the visitor routes must not inherit the fallback, and their Telugu
  // must read as Telugu: a Latin word in a Telugu field is allowed only when
  // scripts/i18n-audit.mjs lists it as everyday English (QR, link, biodata,
  // report). The staff surfaces are deliberately absent: the frame shows no trail
  // there at all, which is the correct answer, not a missing context.
  const visitor = [
    "/contact", "/contact/resolve", "/compare", "/bureau", "/p", "/r",
    "/referral/register", "/review", "/vendors/campaign", "/vendors/kit", "/vendors/register",
    // The two parent routes were reachable with their own page and no redirect, so
    // they get the same treatment: a visitor who lands on /vendors and then clicks
    // into /vendors/kit must not get a trail on one and nothing on the other.
    "/vendors", "/referral",
  ];
  const suppressed = frame.slice(frame.indexOf("const NO_CONTEXT_BAR"), frame.indexOf("function routeKey"));
  for (const key of visitor) {
    const index = frame.indexOf(`"${key}": {`);
    assert.ok(index > 0, `${key} needs a route context of its own`);
    const entry = frame.slice(index, frame.indexOf("},", index));
    assert.match(entry, /intro: "none"/, `${key} owns its h1; the shared band must not add a second one`);
    for (const field of ["zone", "label", "note", "zoneTe", "labelTe", "noteTe"]) {
      const value = (entry.match(new RegExp(`${field}: "([^"]+)"`)) || [])[1] || "";
      assert.ok(value, `${key} needs ${field}`);
    }
    for (const field of ["zoneTe", "labelTe", "noteTe"]) {
      const value = (entry.match(new RegExp(`${field}: "([^"]+)"`)) || [])[1] || "";
      assert.match(value, /[\u0C00-\u0C7F]/, `${key} ${field} must be Telugu`);
      const outside = (value.match(/[A-Za-z][A-Za-z'-]*/g) || []).filter((word) => !ALLOWED_ENGLISH.has(word.toLowerCase()));
      assert.deepEqual(outside, [], `${key} ${field} carries English outside the allow-list: ${outside.join(", ")}`);
    }
    assert.ok(
      !suppressed.includes(`"${key}"`),
      `${key} declares a context but the bar is suppressed for it, so nobody sees it`,
    );
  }
  // A nested route only wins when its own directory declares the context, so a
  // vendor id, a review token or a CMS slug still lands on its parent route.
  assert.match(frame, /if \(ROUTES\[nested\]\) return nested;/);
});

test("no route context carries English outside the allow-list, apart from named initialisms", () => {
  // The same rule the default context is held to, applied to every entry: a Latin
  // word in a Telugu field has to be everyday English the site keeps in English
  // (scripts/i18n-audit.mjs ALLOWED_ENGLISH). The four exceptions are named one by
  // one, not matched by an all-caps pattern, because a pattern would also wave
  // through anything else written in capitals:
  //   RSVP  the reply term on /events, which members meet on the invitation itself
  //   SLO   the reliability term on /status
  //   DR    disaster recovery on /status
  // The audit's own isNonCopy() already treats short all-caps tokens as non-copy,
  // so the guard agrees with the audit instead of inventing a second rule.
  const INITIALISMS = new Set(["RSVP", "SLO", "DR"]);
  const body = frame.slice(frame.indexOf("const ROUTES"), frame.indexOf("\n};", frame.indexOf("const ROUTES")));
  const offenders = [];
  for (const entry of body.matchAll(/^ {2}"([^"]+)": \{(.*)\},?$/gm)) {
    const [, route, rest] = entry;
    for (const field of ["zoneTe", "labelTe", "noteTe", "headlineTe", "leadTe"]) {
      const value = (rest.match(new RegExp(`${field}: '([^']*)'|${field}: "([^"]*)"`)) || []).slice(1).find(Boolean) || "";
      if (!value) continue;
      const outside = (value.match(/[A-Za-z][A-Za-z'-]*/g) || [])
        .filter((word) => !ALLOWED_ENGLISH.has(word.toLowerCase()) && !INITIALISMS.has(word.toUpperCase()));
      if (outside.length) offenders.push(`${route} ${field}: ${outside.join(", ")}`);
    }
  }
  assert.deepEqual(offenders, [], `English outside the allow-list in Telugu route copy:\n${offenders.join("\n")}`);
});

test("the routes that stay deliberately trail-less stay on the suppression list", () => {
  // What this proves: the eight routes below are still listed in NO_CONTEXT_BAR, so
  // the frame still suppresses their context bar. They lost their browser-level
  // assertion when the wave-36 clean-up deleted the community-discovery, editorial
  // community and wedding-tools preview specs, and this is the cheap static stand-in
  // for it.
  //
  // What this does NOT prove: that they render trail-less. This reads the source, not
  // the page. If one of these routes starts rendering a bar - a nested entry added
  // above it, a key removed from the list, the frame's condition changed - this test
  // will still pass. Restoring the browser assertion is the only thing that would
  // catch that, and until it is restored the gap is real. /offline is not in this
  // list because private-offline-preview.spec.ts still asserts its bar count in a
  // browser.
  const suppressed = frame.slice(frame.indexOf("const NO_CONTEXT_BAR"), frame.indexOf("function routeKey"));
  for (const route of ["/castes", "/districts", "/channels", "/stories", "/biodata", "/lagna-patrika", "/muhurtham", "/pelli-choopulu"]) {
    assert.ok(suppressed.includes(`"${route}"`), `${route} must stay on the suppression list until a browser test covers it`);
  }
});

test("route chrome is responsive and keeps the page content in its own layer", () => {
  assert.match(css, /\.route-frame\s*\{/);
  assert.match(css, /\.route-context__note\s*\{[\s\S]*?white-space:\s*nowrap/);
  assert.match(css, /@media \(max-width: 639px\)\s*\{[\s\S]*?\.route-context__note\s*\{\s*display:\s*none/);
  assert.match(css, /\.route-frame__content\s*\{/);
  assert.match(frame, /<aside className="route-context" aria-label=/);
});

test("every non-home route opens with the shared cinematic intro band", () => {
  // One motion vocabulary: the band is the same component everywhere.
  assert.match(frame, /import RouteIntro from "@\/components\/RouteIntro"/);
  assert.match(frame, /<RouteIntro/);
  // Every route declares intro copy in BOTH languages, or opts out explicitly.
  // A route may never inherit an English-only or missing opening.
  const headlineCount = (frame.match(/headline: /g) || []).length;
  assert.equal((frame.match(/headlineTe: /g) || []).length, headlineCount);
  assert.equal((frame.match(/lead: /g) || []).length, headlineCount);
  assert.equal((frame.match(/leadTe: /g) || []).length, headlineCount);
  assert.match(frame, /intro\?: "hero" \| "compact" \| "none"/);
  assert.match(css, /\.mv-intro\s*\{/);
  assert.match(css, /@media \(prefers-reduced-motion: reduce\)\s*\{[\s\S]*?\.mv-intro__glow[\s\S]*?animation: none/);
});

test("a route never gets two <h1>s: the band stands down where the page has its own hero", () => {
  // Pages that already render their own maroon hero + h1 are marked `intro:
  // "none"`; the band is only a hero for pages that have no hero of their own.
  const none = (frame.match(/intro: "none"/g) || []).length;
  assert.ok(none >= 12, `expected the owning pages to opt out, got ${none}`);
  // These workspaces now own their headings. Test both sides of the contract:
  // the frame must stand down AND the route's content must supply an h1.
  // A page may render that h1 itself or open with the shared SceneStage, whose
  // required `title` is the page's one h1. Either way the heading comes from the
  // page's own source; the shared band is what must never add a second one.
  const stage = fs.readFileSync(path.join(ROOT, "src/components/SceneStage.tsx"), "utf8");
  assert.match(stage, /<h1[ >]/, "SceneStage must render the page h1 it is given");
  const workspaceOwners = {
    "/me": "src/app/(telugu)/me/page-client.tsx",
    "/matches": "src/app/(telugu)/matches/page-client.tsx",
    "/requests": "src/app/(telugu)/requests/page-client.tsx",
    "/shortlist": "src/components/ShortlistWorkspace.tsx",
    "/saved-searches": "src/components/SavedSearchWorkspace.tsx",
  };
  for (const [route, source] of Object.entries(workspaceOwners)) {
    const index = frame.indexOf(`"${route}":`);
    assert.ok(index > 0, `${route} missing`);
    const entry = frame.slice(index, frame.indexOf("},", index));
    assert.match(entry, /intro: "none"/, `${route} owns its h1; the shared band must not duplicate it`);
    assert.match(entry, /headlineTe: /, `${route} retains bilingual fallback metadata`);
    const owner = fs.readFileSync(path.join(ROOT, source), "utf8");
    assert.match(owner, /<h1[ >]|<SceneStage/, `${route} must supply its own h1`);
    assert.match(owner, /te \?/, `${route} must retain localized content`);
  }
  for (const owned of ["/register", "/search", "/vendors", "/safety", "/porutham"]) {
    const index = frame.indexOf(`"${owned}": {`);
    assert.ok(index > 0, `${owned} missing`);
    const entry = frame.slice(index, frame.indexOf("},", index));
    assert.match(entry, /intro: "none"/, `${owned} already renders its own h1 and hero`);
  }
});

test("direct profile search uses shared form and action primitives", () => {
  assert.match(search, /import \{ Button, Card, CardBody, Field \} from "@\/components\/ui"/);
  assert.match(search, /<Field id="profile-search-id"/);
  assert.match(search, /<Button type="submit"/);
  assert.match(search, /Contact access requires the owner/);
});

test("a page that opens with SceneStage never renders a second h1 of its own", () => {
  // SceneStage renders the page's one h1 from its required title, so a page that
  // uses it must not add a second one. Four files keep a literal <h1 for a render
  // state that cannot be on screen at the same time as the stage; each is listed
  // with its reason, and a stale entry fails the test so the list cannot rot.
  const EXCLUSIVE_STATE = new Map([
    ["src/components/ShortlistWorkspace.tsx", "the signed-out AuthGate card returns before the stage"],
    ["src/components/SavedSearchWorkspace.tsx", "the signed-out AuthGate card returns before the stage"],
    ["src/app/(telugu)/register/page-client.tsx", "the success-panel branch returns before the stage"],
    ["src/app/(telugu)/search/[id]/ProfileView.tsx", "error and sign-in-required states, which render only when the stage's !err && data branch does not"],
  ]);
  const walk = (dir, acc = []) => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const p = path.join(dir, entry.name);
      if (entry.isDirectory()) walk(p, acc);
      else if (p.endsWith(".tsx")) acc.push(p);
    }
    return acc;
  };
  const withBoth = [];
  const offenders = [];
  for (const file of walk(path.join(ROOT, "src"))) {
    const text = fs.readFileSync(file, "utf8");
    if (!text.includes("<SceneStage") || !/<h1[ >]/.test(text)) continue;
    const rel = path.relative(ROOT, file);
    withBoth.push(rel);
    if (!EXCLUSIVE_STATE.has(rel)) offenders.push(rel);
  }
  assert.deepEqual(offenders, [], `these pages render SceneStage's h1 and another h1: ${offenders.join(", ")}`);
  const stale = [...EXCLUSIVE_STATE.keys()].filter((rel) => !withBoth.includes(rel));
  assert.deepEqual(stale, [], `stale exemptions, these no longer render both: ${stale.join(", ")}`);
});
