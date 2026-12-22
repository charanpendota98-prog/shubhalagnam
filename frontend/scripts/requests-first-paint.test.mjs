/**
 * The first paint of /requests must not assert a session state the server did not
 * establish.
 *
 * The defect this guards: the page rendered the signed-out prompt ("Enter your
 * Profile ID") to a signed-in member, because the client component had no session
 * until its browser probe answered. On a slow connection that wrong state was the
 * page for about ten seconds, and the slower the connection, the more certain a
 * signed-in member was that they had been logged out.
 *
 * This is a SOURCE guard and it is honest about that: it checks the render order and
 * the branches in the component, not the served page. The served-page evidence is the
 * JS-off run recorded with the patch - three curl results, data-session-state
 * signed-in / signed-out / unknown, and the neutral shell carrying neither an ID field
 * nor a member id.
 *
 * It also keeps the other direction: the prompt must still exist for a visitor the
 * server actually found signed out, so the fix cannot quietly take it from them.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

const SRC = path.resolve(import.meta.dirname, '..', 'src');
const read = (p) => fs.readFileSync(path.join(SRC, p), 'utf8');

const PAGE = 'app/(telugu)/requests/page.tsx';
const CLIENT = 'app/(telugu)/requests/page-client.tsx';
const SESSION = 'lib/member-session.ts';

test('the server reads the session cookie before the page is rendered', () => {
  const page = read(PAGE);
  assert.match(page, /import \{ readMemberSession \} from "@\/lib\/member-session"/,
    'the page must read the session on the server');
  assert.match(page, /await readMemberSession\(\)/, 'the page must await the session read');
  assert.match(page, /initialSession=\{session\}/, 'the verdict must reach the client component');
  assert.match(page, /export const dynamic = "force-dynamic"/, 'a per-member page must not be prerendered');
});

test('the session read verifies the cookie instead of trusting its bytes', () => {
  const session = read(SESSION);
  assert.match(session, /cookies\(\)/, 'the cookie must come from the request');
  assert.match(session, /\/api\/auth\/verify/, 'the cookie must be verified against the backend');
  assert.match(session, /"signed-out"/, 'a missing cookie is signed out');
  assert.match(session, /"unknown"/, 'no answer from the backend is unknown, not signed out');
  assert.match(session, /res\.status === 401/, 'a presented-and-rejected credential is signed out');
});

test('the client seeds its member id from the server verdict', () => {
  const client = read(CLIENT);
  assert.match(client, /useState\(serverTsapId\)/,
    'the member id must start from the server verdict, not from an empty string');
  const at = client.indexOf('if (!myId && !signedOutKnown) return <SessionCheckShell');
  assert.ok(at > 0, 'the unresolved session must render the neutral shell');
  const before = client.slice(0, at);
  assert.ok(before.includes('useSession()'), 'the neutral guard must come after the hooks');
});

test('the neutral shell claims nothing about the viewer', () => {
  const client = read(CLIENT);
  const at = client.indexOf('function SessionCheckShell(');
  assert.ok(at > 0, 'the neutral shell must exist');
  const end = client.indexOf('\n}\n', at);
  const body = client.slice(at, end);
  assert.doesNotMatch(body, /Profile ID/, 'the neutral shell must not ask for a profile id');
  assert.doesNotMatch(body, /AuthGate|<Link/, 'the neutral shell must not offer sign-in or register');
  assert.doesNotMatch(body, /myId/, 'the neutral shell must not name a member');
  assert.match(body, /aria-busy="true"/, 'the neutral shell must say it is working');
});

test('a visitor the server found signed out still gets the prompt and the field', () => {
  const client = read(CLIENT);
  assert.match(client, /signedOutKnown = probeSaysSignedOut \|\| serverVerdict === "signed-out"/,
    'signed out needs evidence: the probe answering, or the server finding no cookie');
  assert.match(client, /id="requests-profile-id"/, 'the typed-ID field must still exist for signed-out visitors');
});

test('a probe that got no answer cannot assert signed out', () => {
  const auth = read('lib/auth.ts');
  assert.match(auth, /probeFailed/, 'the session must report a probe that never answered');
  assert.match(auth, /result\.status === 0/, 'status 0 (network error, timeout) must not count as a negative answer');
  const client = read(CLIENT);
  assert.match(client, /probeSaysSignedOut = sessionReady && !authenticated && !probeFailed/,
    'the page must exclude a failed probe from "signed out"');
});

test('the ?id= fallback still applies when the session is signed out', () => {
  // Regression from the first cut: clearing the server-seeded id on a signed-out page
  // returned early, so the ?id= branch never ran and a link to /requests?id=... stopped
  // loading that dashboard (tests/request-safety-actions.spec.ts:176).
  const client = read(CLIENT);
  const at = client.indexOf('if (probeSaysSignedOut) {');
  assert.ok(at > 0, 'the signed-out clear must exist');
  const url = client.indexOf('if (urlIdApplied.current) return;', at);
  assert.ok(url > at, 'the ?id= branch must follow the signed-out clear');
  const between = client.slice(at, url);
  assert.doesNotMatch(between, /return;/, 'clearing the seeded id must not skip the ?id= fallback');
});
