import http from 'node:http';
import { test, expect } from './fixtures/api-watch';
import { PROBE_BACKEND_PORT, PROBE_BASE_URL } from './probe-endpoints.mjs';

/**
 * How many backend reads does ONE profile page view spend?
 *
 * MEASURED, on the standalone build, one profile view, one stub backend:
 *   before the fix: 4 reads.   after the fix: 2 reads.
 *
 * Four, not three, because the page itself reads the profile too: layout
 * generateMetadata, layout render, page generateMetadata and page render. The read is
 * deliberately no-store (a profile can be deleted between renders) and a no-store fetch
 * with an AbortSignal is opted out of React's request memoization, so nothing collapsed
 * them.
 *
 * The fix memoises the read in page.tsx, keyed on the object next/headers returns for
 * the request. It halves the reads and it does not take them to one, and the reason is
 * the thing this spec exists to keep visible: next/headers hands out a different
 * instance to the metadata pass and to the render pass, so the memo dedupes within a
 * phase and resets between them. Swapping the read to `next: { revalidate: 0 }` without
 * the signal was measured too, and it also reports 2: Next's own request memo does not
 * cross that boundary either. So 2 is the floor on React 18 with the mechanisms this app
 * has, and a future change that reports 1 means someone found a request store that does
 * cross it, which is worth knowing about.
 *
 * The assertions below are therefore 2, not 1. They measure requests that actually
 * reach the backend rather than calls to a cache function.
 *
 * AND THE TWO ARE NOW COUNTED SEPARATELY, because #1043 moved the existence probe off
 * /api/search onto /internal/entity-exists/profile/<id>. One view now spends ONE page read
 * on /api/search and ONE probe read on the internal route; the total is still 2, so the
 * claim this spec was written for still holds, but a single number would no longer say
 * which surface grew. Two numbers mean a future change to either one is named rather than
 * averaged, and the probe leaving the visitor's budget is visible here as a path, not only
 * as an argument in a commit message.
 *
 * This spec runs in the `profile-read-count` project, which starts its own app instance
 * with BACKEND_URL pointing at this stub. The two ports are declared once in
 * tests/probe-endpoints.mjs and imported by both the config and this file, so the app
 * and the stub cannot disagree - which is exactly how the first version of this spec was
 * wrong: it counted a stub on 8000 while the gate's shared webServer pointed the app at
 * the control verifier on 8077, and the count would have been zero for a reason that had
 * nothing to do with the reads.
 */

const PROFILE_ID = 'TSAP-READCOUNT-1';

type Counts = { search: number; probe: number; og: number };

async function withStub<T>(profile: { status: number; body: string }, run: (counts: Counts) => Promise<T>): Promise<T> {
  const counts: Counts = { search: 0, probe: 0, og: 0 };
  const stub = http.createServer((req, res) => {
    const url = req.url || '';
    if (url.startsWith('/api/search/')) {
      counts.search += 1;
      res.writeHead(profile.status, { 'Content-Type': 'application/json' });
      res.end(profile.body);
      return;
    }
    if (url.startsWith('/internal/entity-exists/')) {
      // The probe the proxy asks instead of the public route. It answers one word and
      // never a status, and it mirrors the /api/search answer this stub was given: a
      // 404 there is "missing" here, a 200 is "present", and anything else is a backend
      // failure the edge must keep rendering through.
      counts.probe += 1;
      const state = profile.status === 200 ? 'present' : profile.status === 404 ? 'missing' : null;
      if (state) {
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ state }));
      } else {
        res.writeHead(500, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ detail: 'internal error' }));
      }
      return;
    }
    if (url.startsWith('/api/og/')) {
      counts.og += 1;
      res.writeHead(200, { 'Content-Type': 'image/png' });
      res.end(Buffer.from([0x89, 0x50, 0x4e, 0x47]));
      return;
    }
    // Anything else the page asks for: an empty, successful, harmless answer.
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end('{}');
  });
  await new Promise<void>((resolve, reject) => {
    stub.once('error', reject);
    stub.listen(PROBE_BACKEND_PORT, '127.0.0.1', resolve);
  });
  try {
    return await run(counts);
  } finally {
    await new Promise<void>((resolve) => stub.close(() => resolve()));
  }
}

const FOUND = { status: 200, body: JSON.stringify({ tsap_id: PROFILE_ID, full_name: 'Read Count Probe', age: 30 }) };

test('one profile page view spends TWO backend reads, not four', async ({ request, baseURL }) => {
  expect(baseURL, 'this spec runs only in the profile-read-count project, which starts the app on the probe port').toBe(PROBE_BASE_URL);
  const counts = await withStub(FOUND, async (counts) => {
    const response = await request.get(`/search/${PROFILE_ID}`);
    expect(response.status()).toBe(200);
    const html = await response.text();
    // The page really rendered the profile this stub served, so the count below is a
    // count of reads for a view that happened.
    expect(html).toContain('Read Count Probe');
    return counts;
  });
  expect(counts.search, `page reads for one profile view: ${counts.search}`).toBe(1);
  expect(counts.probe, `probe reads for one profile view: ${counts.probe}`).toBe(1);
  expect(
    counts.search + counts.probe,
    `backend reads for one profile view: ${counts.search + counts.probe} (page ${counts.search} + probe ${counts.probe})`,
  ).toBe(2);
});

test('the same view on the english route also spends TWO reads', async ({ request, baseURL }) => {
  expect(baseURL, 'this spec runs only in the profile-read-count project, which starts the app on the probe port').toBe(PROBE_BASE_URL);
  const counts = await withStub(FOUND, async (counts) => {
    const response = await request.get(`/en/search/${PROFILE_ID}`);
    expect(response.status()).toBe(200);
    return counts;
  });
  expect(counts.search, `page reads for one english profile view: ${counts.search}`).toBe(1);
  expect(counts.probe, `probe reads for one english profile view: ${counts.probe}`).toBe(1);
  expect(
    counts.search + counts.probe,
    `backend reads for one english profile view: ${counts.search + counts.probe} (page ${counts.search} + probe ${counts.probe})`,
  ).toBe(2);
});

test('a missing profile is still missing after the collapse, and an outage is still unknown', async ({ request, baseURL }) => {
  expect(baseURL, 'this spec runs only in the profile-read-count project, which starts the app on the probe port').toBe(PROBE_BASE_URL);
  // 404 whose body names a missing profile: the page says the member does not exist.
  await withStub({ status: 404, body: JSON.stringify({ detail: 'Approved active profile not found' }) }, async () => {
    const response = await request.get(`/search/${PROFILE_ID}`);
    expect(response.status()).toBe(404);
    // The app's own not-found panel, not the framework's bare error document. The
    // selector is the one locale-not-found.spec.ts already relies on, so this asserts
    // the panel rather than a copy string that a Telugu edit could change.
    expect(await response.text()).toContain('mv-missing-page');
  });
  // 502 whose body happens to contain the same words: an outage, NOT a missing member.
  // A DIFFERENT id, deliberately: the proxy remembers a definite miss for this path for
  // ENTITY_MISS_TTL_MS (60s), so asking again for the same id would answer from that
  // negative cache and this assertion would measure the cache, not the outage rule.
  await withStub({ status: 502, body: JSON.stringify({ detail: 'Approved active profile not found' }) }, async () => {
    const response = await request.get(`/search/${PROFILE_ID}-OUTAGE`);
    expect(response.status()).not.toBe(404);
  });
});
