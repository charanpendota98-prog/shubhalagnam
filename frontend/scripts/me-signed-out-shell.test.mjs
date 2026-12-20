/**
 * A signed-out caller must not be served a member control on /me.
 *
 * Found on ba9a4b5e: "Hide profile" / "ప్రొఫైల్ దాచు" was in the served HTML at both widths in
 * both locales, drawn and enabled, and hydration removed it about 0.7s later. A visitor with
 * JavaScript off kept a control that does nothing forever.
 *
 * This is a SOURCE guard, and it is honest about that: it checks the render order in the
 * component, not the served page. The served-page evidence is the JS-off run recorded with the
 * patch - no button, label absent from the body, both locales, both widths.
 *
 * It also keeps the other direction: the member toolbar must still render once the session is
 * known and authenticated, so the fix cannot quietly hide the control from members too.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

const PAGE = path.resolve(
  import.meta.dirname, '..', 'src', 'app', '(telugu)', 'me', 'page-client.tsx',
);
const src = fs.readFileSync(PAGE, 'utf8');

test('the unresolved session renders a shell with no member control', () => {
  const at = src.indexOf('if (!sessionReady) return (');
  assert.ok(at > 0, 'the component must return early while the session is unresolved');
  const end = src.indexOf(');', at);
  const branch = src.slice(at, end);
  assert.doesNotMatch(branch, /Hide profile|ప్రొఫైల్ దాచు/, 'the unresolved branch renders a member control');
  assert.doesNotMatch(branch, /<button/, 'the unresolved branch renders a button');
});

test('a signed-out caller gets the login gate, not the account shell', () => {
  const at = src.indexOf('if (!sessionAuthenticated) return (');
  assert.ok(at > 0, 'the component must return the login gate for a signed-out caller');
  const end = src.indexOf(');', at);
  const branch = src.slice(at, end);
  assert.match(branch, /AuthGate/, 'the signed-out branch must render the login gate');
  assert.doesNotMatch(branch, /Hide profile|ప్రొఫైల్ దాచు/, 'the signed-out branch renders a member control');
});

test('both early returns come before the member toolbar', () => {
  // The toolbar button itself, not the "Hide profile from public search" confirm inside the
  // dialog that only opens when a member clicks it.
  const label = src.indexOf('<span>{te ? "ప్రొఫైల్ దాచు" : "Hide profile"}</span>');
  assert.ok(label > 0, 'the member toolbar must still exist for signed-in members');
  assert.ok(src.indexOf('if (!sessionReady) return (') < label, 'the unresolved guard must precede the toolbar');
  assert.ok(src.indexOf('if (!sessionAuthenticated) return (') < label, 'the signed-out guard must precede the toolbar');
});
