import {test,expect} from '@playwright/test';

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
