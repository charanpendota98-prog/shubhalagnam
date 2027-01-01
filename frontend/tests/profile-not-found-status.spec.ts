import {test,expect} from './fixtures/api-stub-guard';

/**
 * An unknown profile id must answer a real 404, not a 200 that merely looks like
 * a not-found page.
 *
 * The page renders its profile client-side, so the route asks the backend once,
 * server-side, and only an answer that says a profile was not found flips the
 * status (see profileState() in the route). The test fixture answers that shape
 * for ids starting with MISSING-, which is why this spec uses one: the other
 * profile specs depend on the generic 404 and must keep rendering a profile.
 *
 * What a visitor sees is asserted in the browser, because the not-found UI in
 * this route group is a client component: the status is what crawlers and uptime
 * checks read, the visible page is what the member reads.
 */
for (const lang of ['te', 'en']) test(`unknown profile id is a real 404 that renders the not-found page ${lang}`, async ({request, browser}) => {
  const path = `${lang === 'en' ? '/en' : ''}/search/MISSING-PROFILE-404`;
  const response = await request.get(path);
  expect(response.status(), `${path} status`).toBe(404);
  expect(response.headers()['content-type'] || '').toContain('text/html');
  expect(response.headers()['cache-control'] || '', `${path} cache-control`).toContain('no-store');

  const context = await browser.newContext();
  const page = await context.newPage();
  const landed = await page.goto(path);
  expect(landed?.status(), `${path} status in a browser`).toBe(404);
  await expect(page.locator('h1')).toHaveText(
    lang === 'en' ? 'This page was not found (404)' : 'ఈ పేజీ దొరకలేదు (404)'
  );
  await expect(page.locator('a[href^="tel:"]')).toHaveCount(0);
  await context.close();
});

test('a profile the backend answers is still a 200', async ({request}) => {
  // An id the backend does not call "not found" keeps the page as it is today.
  // /search itself must not inherit the profile status rule either.
  expect((await request.get('/search/ANY-OTHER-ID')).status()).toBe(200);
  expect((await request.get('/search')).status()).toBe(200);
});

// The CMS custom pages answer the same way, from the same class of cause: the
// page renders in the browser, so the shell used to answer 200 for every slug.
for (const lang of ['te', 'en']) test(`unknown CMS page slug is a real 404 that renders the not-found page ${lang}`, async ({request, browser}) => {
  const path = `${lang === 'en' ? '/en' : ''}/p/MISSING-CMS-404`;
  const response = await request.get(path);
  expect(response.status(), `${path} status`).toBe(404);
  expect(response.headers()['content-type'] || '').toContain('text/html');

  const context = await browser.newContext();
  const page = await context.newPage();
  const landed = await page.goto(path);
  expect(landed?.status(), `${path} status in a browser`).toBe(404);
  await expect(page.locator('h1')).toHaveText(
    lang === 'en' ? 'This page was not found (404)' : 'ఈ పేజీ దొరకలేదు (404)'
  );
  await context.close();
});

test('a published CMS page is still a 200', async ({request}) => {
  expect((await request.get('/p/fictional-guide')).status()).toBe(200);
  expect((await request.get('/en/p/fictional-guide')).status()).toBe(200);
});

test('a real page keeps the public cache while a missing profile does not', async ({request}) => {
  // Both halves on one run: the miss above must not be shareable, and the fix must not
  // have taken the cache off pages that cannot miss.
  const home = await request.get('/');
  expect(home.status()).toBe(200);
  expect(home.headers()['cache-control'] || '', 'home cache-control').toContain('s-maxage=600');
  const missing = await request.get('/search/MISSING-PROFILE-404');
  expect(missing.status()).toBe(404);
  expect(missing.headers()['cache-control'] || '', 'missing profile cache-control').toContain('no-store');
});
