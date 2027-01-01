import { test, expect } from './fixtures/api-stub-guard';

/**
 * ONE robots DIRECTIVE PER RESPONSE, AND NEVER "index" ON A 404.
 *
 * On 20 Dec 2026 the live site served two robots tags on every 404 family: the site
 * shell's "index, follow" next to the "noindex" Next emits for a not-found response.
 * On /org, /castes and /p that meant a 404 instructing a crawler to index it.
 *
 * The static half (scripts/robots-one-directive-static.test.mjs) stops the two causes
 * at the source: a layout declaring index:true, and a 404-capable segment declaring a
 * directive of its own. This half reads the response, because the source being right
 * and the bytes being right are different claims.
 */

const NOT_FOUND_ROUTES = [
  '/org/tsap-no-such-org-qa',
  '/en/org/tsap-no-such-org-qa',
  '/p/no-such-guide-qa',
  '/en/p/no-such-guide-qa',
  '/castes/no-such-caste-qa-bride',
  '/en/castes/no-such-caste-qa-bride',
  '/this-route-does-not-exist-qa',
  '/en/this-route-does-not-exist-qa',
];

const PUBLIC_ROUTES = ['/', '/castes', '/en/castes/reddy-groom', '/terms'];

async function robotsOf(request: any, route: string) {
  const res = await request.get(route);
  const html = await res.text();
  const directives = [...html.matchAll(/<meta[^>]+name=["']robots["'][^>]*content=["']([^"']*)["']/gi)].map((m) => m[1]);
  return { status: res.status(), directives };
}

// The /p guide route decides "missing" from the backend answer, and this suite runs
// against a stub that answers every path with 404, so its status is not stable here.
// Its robots contract is, so that is what is asserted; the status assertion is kept
// for the routes whose 404 does not depend on a backend read.
const STATUS_IS_STABLE = (route: string) => !route.includes('/p/');

for (const route of NOT_FOUND_ROUTES) {
  test(`${route} answers with at most one robots directive, and it says noindex`, async ({ request }) => {
    const { status, directives } = await robotsOf(request, route);
    if (STATUS_IS_STABLE(route)) expect(status, `${route} did not answer 404`).toBe(404);
    expect(directives.length, `${route} served ${directives.length} robots directives: ${JSON.stringify(directives)}`).toBeLessThanOrEqual(1);
    for (const d of directives) {
      expect(d, `${route} tells a crawler to index a 404`).toMatch(/noindex/i);
      expect(d, `${route} tells a crawler to follow a 404`).not.toMatch(/follow(?!.*noindex)/i);
    }
  });
}

for (const route of PUBLIC_ROUTES) {
  test(`${route} serves at most one robots directive`, async ({ request }) => {
    const { directives } = await robotsOf(request, route);
    expect(directives.length, `${route} served ${directives.length}: ${JSON.stringify(directives)}`).toBeLessThanOrEqual(1);
  });
}
