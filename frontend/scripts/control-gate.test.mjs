/**
 * The control gate: three answers, and the count that says which routes change behaviour.
 *
 * WHAT THIS FILE IS FOR. The gate used to be a boolean (control-session.ts: `res.ok`, `false` in
 * the catch), so "the backend rejected this credential", "there was no credential" and "the
 * backend did not answer" were one value. Two policies read it: the portal redirects a
 * non-verified visitor to the login, and the self-hiding dashboards answer 404 once a credential
 * fails. A signed-in owner whose backend hiccuped was therefore told their dashboard does not
 * exist, or that they must sign in again. The dashboard components already knew the difference
 * (Dashboard.tsx:1300 separates a 401 from a failed read); the gate ran first, so that copy was
 * unreachable. The failure was ordering.
 *
 * WHAT IT ASSERTS. The decision contract for every policy and every verdict, counted; the reader's
 * three states driven through a stub fetch; and that the call sites actually use them, including
 * the one route that hid itself in its page but was never declared to the gate
 * (/admin/erasures, which answered 200 with a 404 body).
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

import {
  controlGateDecision, controlGateStatus,
  GATE_NEXT, GATE_REDIRECT, GATE_NOT_FOUND, GATE_UNAVAILABLE,
} from '../src/lib/control-gate.mjs';
import { readControlSession, verifyControlCookie } from '../src/lib/control-session.mjs';

const ROOT = path.resolve(import.meta.dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

/* The route table is data in a .ts module; read the three arrays so the count below is over the
   real list rather than a copy of it that can drift. */
const routesSrc = read('src/lib/restricted-routes.ts');
const list = (name) => {
  const m = routesSrc.match(new RegExp(`export const ${name} = \\[([^\\]]*)\\]`));
  assert.ok(m, `${name} must be a literal array in restricted-routes.ts`);
  return [...m[1].matchAll(/"([^"]+)"/g)].map((x) => x[1]);
};
const HIDDEN = list('HIDDEN_ROUTES');
const PORTAL = list('PORTAL_ROUTES');
const RETIRED = list('RETIRED_ROUTES');

const decide = (policy, sessionPresent, verdict) => controlGateDecision(policy, { sessionPresent, verdict });

test('a verified session changes nothing on the routes that render, and a retired console still forwards', () => {
  for (const route of HIDDEN) assert.equal(decide('hidden', true, 'verified'), GATE_NEXT, `${route} must render for a verified session`);
  for (const route of PORTAL) assert.equal(decide('portal', true, 'verified'), GATE_NEXT, `${route} must render for a verified session`);
  /* The retired consoles never verify: they only ever forward to the login, session or not. */
  for (const route of RETIRED) assert.equal(decide('retired', true, 'verified'), GATE_REDIRECT, `${route} always forwards`);
});

test('a rejected credential keeps today\'s behaviour: redirect without one, 404 with one', () => {
  let redirects = 0, notFounds = 0;
  for (const route of PORTAL) { assert.equal(decide('portal', true, 'rejected'), GATE_REDIRECT, route); redirects++; }
  for (const route of HIDDEN) {
    assert.equal(decide('hidden', false, 'rejected'), GATE_REDIRECT, `${route} with no cookie`);
    assert.equal(decide('hidden', true, 'rejected'), GATE_NOT_FOUND, `${route} with a rejected cookie`);
    redirects++; notFounds++;
  }
  for (const route of RETIRED) { assert.equal(decide('retired', true, 'rejected'), GATE_REDIRECT, route); redirects++; }
  assert.equal(redirects, PORTAL.length + HIDDEN.length + RETIRED.length);
  assert.equal(notFounds, HIDDEN.length);
});

test('an unanswerable backend is neither a 404 nor a login redirect, on any gated route', () => {
  let unavailable = 0;
  for (const policy of ['hidden', 'portal']) {
    for (const sessionPresent of [true, false]) {
      const decision = decide(policy, sessionPresent, 'unknown');
      assert.equal(decision, GATE_UNAVAILABLE, `${policy} (cookie: ${sessionPresent}) must say "could not check"`);
      assert.notEqual(decision, GATE_NOT_FOUND, 'unknown must never be shown as a missing page');
      assert.notEqual(decision, GATE_REDIRECT, 'unknown must never be shown as "sign in again"');
      unavailable++;
    }
  }
  assert.equal(unavailable, 4);
  // A retired console never verifies, so its verdict is never unknown; it keeps forwarding.
  for (const route of RETIRED) assert.equal(decide('retired', true, 'unknown'), GATE_REDIRECT, route);
});

test('the status the proxy sets: 404 and 503 only, never on a render', () => {
  assert.equal(controlGateStatus(GATE_NEXT), null);
  assert.equal(controlGateStatus(GATE_REDIRECT), null);
  assert.equal(controlGateStatus(GATE_NOT_FOUND), 404);
  assert.equal(controlGateStatus(GATE_UNAVAILABLE), 503);
});

test('the reader has three answers, and only 401/403 are a rejection', async () => {
  const withStatus = (status) => async () => new Response('{}', { status });
  assert.equal((await readControlSession('cookie', { fetchImpl: withStatus(200) })).state, 'verified');
  assert.equal((await readControlSession('cookie', { fetchImpl: withStatus(401) })).state, 'rejected');
  assert.equal((await readControlSession('cookie', { fetchImpl: withStatus(403) })).state, 'rejected');
  for (const status of [500, 502, 503, 429, 404, 400]) {
    assert.equal((await readControlSession('cookie', { fetchImpl: withStatus(status) })).state, 'unknown', `a ${status} is not a rejection`);
  }
  assert.equal((await readControlSession('cookie', { fetchImpl: async () => { throw new TypeError('fetch failed'); } })).state, 'unknown');
  assert.equal((await readControlSession(undefined, { fetchImpl: withStatus(200) })).state, 'rejected', 'no cookie is a rejection, and no call is made');
});

test('the reader keeps the deadline', async () => {
  let seen;
  const fetchImpl = async (url, init) => { seen = init; return new Response('{}', { status: 200 }); };
  await readControlSession('cookie', { fetchImpl });
  assert.ok(seen?.signal instanceof AbortSignal, 'the control check must carry a deadline');
  assert.equal(seen.cache, 'no-store');
  assert.equal(await verifyControlCookie('cookie', { fetchImpl }), true, 'the boolean wrapper still answers the fail-closed question');
  assert.equal(await verifyControlCookie('cookie', { fetchImpl: async () => new Response('{}', { status: 500 }) }), false);
});

test('the proxy and the pages use the three states rather than the boolean', () => {
  const proxy = read('src/proxy.ts');
  assert.match(proxy, /readControlSession\(/, 'the gate must ask for the verdict, not a boolean');
  assert.match(proxy, /controlGateDecision\(/, 'the gate must use the shared decision');
  assert.match(proxy, /x-control-verdict/, 'the gate must hand its verdict to the page');
  assert.doesNotMatch(proxy, /verifyControlCookie/, 'the proxy must not fall back to the two-state helper');
  const page = read('src/lib/control-page.ts');
  assert.match(page, /controlVerdict\(/, 'the page must read the forwarded verdict');
  assert.match(page, /x-control-verdict/, 'the page must read the header the gate sets');
  assert.match(page, /readControlSession\(/, 'the page must have a fallback when the header is absent');
});

test('every gated page branches on "unknown" and renders the honest page', () => {
  const files = [];
  const walk = (dir) => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) walk(full);
      else if (entry.name === 'page.tsx') files.push(full);
    }
  };
  walk(path.join(ROOT, 'src/app'));
  const gated = files.filter((f) => read(path.relative(ROOT, f)).includes('controlVerdict('));
  assert.ok(gated.length >= 8, `expected the eight gated pages, found ${gated.length}`);
  for (const f of gated) {
    const src = read(path.relative(ROOT, f));
    assert.match(src, /verdict === "unknown"[\s\S]{0,80}SessionUnchecked/, `${path.relative(ROOT, f)} must render the could-not-check page`);
  }
  /* And every page that gates itself must be a route the proxy gates, which is the check that
     would have caught /admin/erasures: it hid itself in the page and was never declared. */
  for (const f of gated) {
    const rel = path.relative(path.join(ROOT, 'src/app'), f).replace(/\/page\.tsx$/, '').replace(/^\(telugu\)|^\(english\)\/en/, '').replace(/^\/?/, '/');
    const base = rel.replace(/\/+$/, '') || '/';
    assert.ok([...HIDDEN, ...PORTAL, ...RETIRED].includes(base), `${base} gates itself but is not declared in restricted-routes.ts`);
  }
});
