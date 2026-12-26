/**
 * The /safety payload must never render a failed read as an empty answer.
 *
 * WHAT THIS FILE USED TO ASSERT, AND WHY IT CHANGED. It pinned the exact expression
 * `categories: Array.isArray(payload?.report_categories) ? payload.report_categories : []`
 * in both routes, with the comment "an unreadable payload must yield an empty list rather
 * than a guess". That is the defect written down as a rule: the served bytes of /safety
 * then carried a report chooser with zero options and a tips box saying "Loading…", and
 * neither a visitor without JavaScript nor a crawler could tell that from a site with no
 * safety categories at all. A test that blesses the blank state is how it survived.
 *
 * WHAT IT ASSERTS NOW. The read answers with a state as well as content
 * (src/lib/safety-content.mjs):
 *   ok        the backend answered; an empty array here is a real "none" and renders as one;
 *   degraded  non-200, a throw, or a 200 whose payload does not carry both arrays.
 * The tests below drive the loader with stub reads, so the distinction is checked by
 * behaviour rather than by a string match, and then pin the two things a source check can
 * still get wrong: a route that forgets to pass the state, and a client that renders the
 * empty list as if it were the answer.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

const ROOT = path.resolve(import.meta.dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

const json = (body, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } });

async function loadWith(impl) {
  const { loadSafetyContent } = await import('../src/lib/safety-content.mjs');
  return loadSafetyContent(impl, 'http://backend.test');
}

test('a failed read is degraded, never an empty answer', async () => {
  const serverError = await loadWith(async () => json({ detail: 'boom' }, 500));
  assert.equal(serverError.readState, 'degraded', 'a 500 is a read we could not do, not "there are none"');
  assert.deepEqual(serverError.categories, []);

  const thrown = await loadWith(async () => { throw new TypeError('fetch failed'); });
  assert.equal(thrown.readState, 'degraded', 'a dropped connection must not read as an empty list');

  const notJson = await loadWith(async () => new Response('<html>proxy error</html>', { status: 200 }));
  assert.equal(notJson.readState, 'degraded', 'a 200 that is not our payload is still a read we could not use');

  const halfShape = await loadWith(async () => json({ tips: [] }));
  assert.equal(halfShape.readState, 'degraded', 'a payload missing the categories is unreadable, not empty');
});

test('a real answer is ok, including a real empty one', async () => {
  const empty = await loadWith(async () => json({ tips: [], report_categories: [] }));
  assert.equal(empty.readState, 'ok', 'the backend saying "none" is an answer, and it carries no degraded marker');
  assert.deepEqual(empty.tips, []);
  assert.deepEqual(empty.categories, []);

  const full = await loadWith(async () => json({
    tips: [{ icon: '💰', title: 'x', telugu: 'x', en: 'x' }],
    report_categories: [{ key: 'fake_profile', en: 'Fake profile', te: 'నకిలీ', severity: 'high', desc: 'd' }],
  }));
  assert.equal(full.readState, 'ok');
  assert.equal(full.tips.length, 1);
  assert.equal(full.categories[0].key, 'fake_profile');
});

test('the read keeps the render deadline: it goes through serverRead', async () => {
  const src = read('src/lib/safety-content.mjs');
  assert.match(src, /import \{ serverRead \} from "\.\/server-read\.mjs"/, 'the read must carry the render deadline');
  assert.match(src, /read = serverRead/, 'the default read is the deadline-carrying one');
});

test('both routes pass the state to the client instead of a bare empty list', () => {
  for (const rel of ['src/app/(telugu)/safety/page.tsx', 'src/app/(english)/en/safety/page.tsx']) {
    const src = read(rel);
    assert.match(src, /import \{ loadSafetyContent \} from "@\/lib\/safety-content\.mjs"/,
      `${rel} must use the shared read, so both locales answer the same way`);
    assert.match(src, /initialReadState=\{readState\}/, `${rel} must hand the client the read's state`);
    assert.doesNotMatch(src, /return \{ tips: \[\], categories: \[\] \}/,
      `${rel} must not collapse a failed read into an empty answer`);
  }
});

test('the client renders a visible degraded state, not a permanent Loading placeholder', () => {
  const client = read('src/app/(telugu)/safety/page-client.tsx');
  assert.match(client, /readState === "degraded"/, 'the client must branch on the state');
  assert.match(client, /data-read-state="degraded"/, 'the degraded surface must be marked in the served bytes');
  assert.match(client, /could not be loaded just now/, 'the member must be told the tips could not be loaded');
  /* The placeholder may only be rendered when the read is not known to have failed. */
  const placeholder = client.indexOf('"Load అవుతుంది…"');
  assert.ok(placeholder > 0, 'the loading placeholder still exists for the in-flight case');
  assert.ok(client.lastIndexOf('readState === "degraded"', placeholder) > 0,
    'the loading placeholder must sit in the not-degraded branch');
});

test('an empty chooser says why it is empty, and only a failed read carries the marker', () => {
  const client = read('src/app/(telugu)/safety/page-client.tsx');
  assert.match(client, /cats\.map\(\(c\) => <option/, 'the options still render from the server answer');
  assert.match(client, /cats\.length === 0 && \(/, 'an empty chooser must render its own explanation');
  assert.match(client, /"data-read-surface": "safety-categories"/, 'the chooser names its surface when degraded');
  assert.match(client, /cats\.length === 0 && readState === "degraded"/,
    'the marker must be conditional: a real empty answer carries none');
});
