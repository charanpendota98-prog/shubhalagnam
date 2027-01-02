import {test,expect} from './fixtures/api-watch';
import {INTERNAL_PROBE_TOKEN,TOKEN_BACKEND_URL} from './probe-endpoints.mjs';

/**
 * The 404 contract with INTERNAL_SNAPSHOT_TOKEN configured on BOTH ends.
 *
 * Why this spec exists at all: the internal entity probe is credential-gated when the
 * owner sets INTERNAL_SNAPSHOT_TOKEN, and an edge that does not present the credential is
 * refused on every request. The verdict then stays "unknown" - which is the correct answer
 * for a backend that cannot be asked - and every missing profile renders 200 again, with
 * nothing red anywhere. So the hardening step, taken exactly as the route's docstring
 * invites, would switch the 404 contract off silently. This is the run that would go red
 * instead.
 *
 * The project it runs in starts two things: a fixture that DEMANDS the header
 * (tests/fixtures/control-verifier.mjs with INTERNAL_SNAPSHOT_TOKEN set) and an app
 * instance given the same token, so the proxy has something to send.
 *
 * The first test is the one that keeps the rest honest. If the fixture ever stopped
 * demanding the header, every other assertion here would pass whether or not the proxy
 * sent anything, and the spec would be measuring its own fixture.
 */

test('the fixture really refuses a probe that presents no credential', async ({request}) => {
  const anonymous = await request.get(`${TOKEN_BACKEND_URL}/internal/entity-exists/profile/MISSING-0001`);
  expect(
    anonymous.status(),
    'without the header this fixture must refuse, or the rest of this file proves nothing',
  ).toBe(403);

  const presented = await request.get(`${TOKEN_BACKEND_URL}/internal/entity-exists/profile/MISSING-0001`, {
    headers: {'X-Internal-Snapshot': INTERNAL_PROBE_TOKEN},
  });
  expect(presented.status(), 'the fixture must answer when the credential is presented').toBe(200);
  expect((await presented.json()).state, 'and it must still say missing for a missing id').toBe('missing');
});

test('a missing id still answers 404 when the token is configured', async ({request}) => {
  const res = await request.get('/search/MISSING-0001');
  expect(res.status(), '/search/MISSING-0001 status with the token configured').toBe(404);
  expect(
    res.headers()['cache-control'] || '',
    'a miss must not be shareable, token or no token',
  ).toContain('no-store');
  const raw = await res.text();
  expect(raw, 'the document must carry a lang attribute').toMatch(/<html[^>]*lang="(te|en)-IN"/);
  expect(raw, 'the document must carry the app header, not a bare shell').toMatch(/<header|<nav/);
  expect(raw, 'a framework error document is not a page').not.toContain('__next_error__');
});

test('a real id still answers 200 when the token is configured', async ({request}) => {
  const res = await request.get('/search/PRESENT-0001');
  expect(res.status(), '/search/PRESENT-0001 must not be turned into a 404 by the credential').toBe(200);
});

test('a backend failure is still not reported as a missing id', async ({request}) => {
  const res = await request.get('/search/BOOM-0001');
  expect(res.status(), '/search/BOOM-0001 must not become a 404 because the backend is down').toBe(200);
});
