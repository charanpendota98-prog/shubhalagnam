// Guards for the matches page's first paint (plan ids WT-01, MT-01, MT-02, MT-04, STA-04).
//
// Each assertion below stands for a decision that is easy to undo by accident:
// the filter panel is the largest block of markup on the site, and the session is
// resolved in the browser, so a careless edit either ships ~200 KB of controls to
// a visitor who cannot use them, or shows one audience a frame of the other's page.
// The tests read the source because that is what the regression would look like.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const app = join(here, "..", "src", "app", "(telugu)");
const client = readFileSync(join(app, "matches", "page-client.tsx"), "utf8");
const server = readFileSync(join(app, "matches", "page.tsx"), "utf8");
const css = readFileSync(join(app, "matches", "workspace.css"), "utf8");
const login = readFileSync(join(app, "login", "page-client.tsx"), "utf8");

test("WT-01: the filter panel is not rendered until the session resolves", () => {
  assert.match(client, /const showFilterUI = sessionReady;/, "the panel must be gated on the session probe");
  assert.match(
    client,
    /\{showFilterUI && \(\s*<div style=\{\{ overflowY: "auto" \}\}/,
    "the desktop filter sidebar must sit behind showFilterUI; an unguarded sidebar puts every caste, district and astrology option back into the served HTML",
  );
});

test("WT-01: nothing is searched before the session is known", () => {
  assert.match(client, /if \(!sessionReady\) return;/, "the search effect must wait for the probe");
  assert.match(client, /if \(!sessionAuthenticated\) \{\s*setSigninRequired\(true\);/, "a signed-out visitor gets the gate, not a search request whose only answer is 'sign in'");
  assert.match(client, /const sessionPending = !sessionReady;/, "the pending state must be derived from the probe");
});

test("MT-01 / STA-04: both first-frame states are served, and CSS shows exactly one", () => {
  assert.match(client, /className="mv-pending-first-frame"/, "the loading skeleton needs its first-frame wrapper");
  assert.match(client, /className="mv-gate-first-frame"/, "the sign-in card needs its first-frame wrapper");
  assert.match(server, /mv_member_csrf=/, "the first-paint hint reads the CSRF cookie set by the same login response");
  assert.match(server, /classList\.add\('mv-member-hint'\)/, "the hint must set the class the stylesheet keys on");
  assert.match(css, /\.mv-member-hint \.mv-gate-first-frame \{ display: none !important; \}/, "a member must never paint the sign-in card");
  assert.match(css, /html:not\(\.mv-member-hint\) \.mv-pending-first-frame \{ display: none !important; \}/, "a visitor must get the sign-in card, not a skeleton, in the served HTML");
});

test("MT-02: the gate names what signing in unlocks", () => {
  for (const line of ["See the profiles that match your filters.", "Save a search and open it again later.", "Hide the profiles you have already seen."]) {
    assert.ok(client.includes(line), `the gate must name this unlock: ${line}`);
  }
  assert.match(client, /href=\{`\/login\?next=\$\{encodeURIComponent\(returnHref\)\}`\}/, "the sign-in link must carry the page back to the filters the visitor chose");
  assert.match(client, /href="\/register"/, "the gate needs a register route beside sign-in");
});

test("MT-04: the login page returns to ?next only when it is a same-site path", () => {
  assert.match(login, /const safeNextPath = \(\) =>/, "login must read the return path");
  assert.match(login, /raw\.startsWith\("\/"\)/, "only an absolute path is a return target");
  assert.match(login, /raw\.startsWith\("\/\/"\)/, "a protocol-relative URL must be refused, or this is an open redirect");
  assert.match(login, /router\.push\(next \|\| \(hasAccount \? "\/requests"/, "the return path wins only for an account that can sign in");
});
