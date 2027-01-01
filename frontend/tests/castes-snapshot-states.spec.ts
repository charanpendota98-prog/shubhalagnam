import {test,expect} from '@playwright/test';
import http from 'node:http';

/**
 * The community hub must not serve a normal-looking page when its data layer refused.
 *
 * The defect: loadCommunitySnapshot returned null for three different facts - a refused read,
 * an unreadable payload, or a count withheld by policy - and the hub printed one sentence for
 * all three ("The current count is not available right now"). With the backend down the site
 * still served 200 with ~5,100 characters of normal copy, and nothing anywhere reported it.
 *
 * The three states now render differently, and this spec reads the PAGE, not the status code:
 *   refused read  -> the unavailable panel, and none of the three count sentences
 *   policy closed -> the policy sentence, no panel
 *   answered      -> the count sentence
 *
 * The backend is a real socket the page's server-side fetch actually talks to, not a mocked
 * function: the loader only ever sees throw, non-2xx or timeout, so a stub that answers 500
 * on /internal/community-snapshot drives exactly the branch a dead backend drives. Each state
 * uses a different community because the loader caches one answer per community.
 */
const PORT = Number(process.env.SNAPSHOT_STUB_PORT || 8000);

const stub = http.createServer((req, res) => {
  const url = req.url || '';
  if (url.startsWith('/internal/community-snapshot')) {
    const caste = new URL(url, 'http://stub').searchParams.get('caste') || '';
    if (/brahmin/i.test(caste)) {
      res.writeHead(500, {'content-type': 'application/json'});
      res.end(JSON.stringify({error: 'store unavailable'}));
      return;
    }
    if (/reddy/i.test(caste)) {
      res.writeHead(200, {'content-type': 'application/json'});
      res.end(JSON.stringify({total: 7, preview: [], counts_published: false}));
      return;
    }
    res.writeHead(200, {'content-type': 'application/json'});
    res.end(JSON.stringify({total: 12, preview: [], counts_published: true}));
    return;
  }
  res.writeHead(200, {'content-type': 'application/json'});
  res.end(JSON.stringify({success: true, items: [], plans: [], banners: [], offers: []}));
});

test.beforeAll(async () => {
  await new Promise<void>((resolve, reject) => {
    stub.once('error', reject);
    stub.listen(PORT, '127.0.0.1', () => resolve());
  });
});

test.afterAll(async () => {
  await new Promise<void>((resolve) => stub.close(() => resolve()));
});

const sentences = (page: import('@playwright/test').Page) => page.evaluate(() => {
  const text = document.body.innerText;
  return {
    panel: Boolean(document.querySelector('[data-community-unavailable="true"]')),
    // The sentence that hid the failure, in both locales.
    old: /count is not available right now|ప్రస్తుత లెక్క ఇప్పుడు అందుబాటులో లేదు/.test(text),
    policy: /Counts and previews are not published|లెక్క, ప్రివ్యూ ఇంకా ప్రచురించడం లేదు/.test(text),
    count: /approved profiles are recorded|ఆమోదించిన ప్రొఫైళ్లు/.test(text),
    zero: /No approved profile in this community yet|ఆమోదించిన ప్రొఫైల్ లేదు/.test(text),
  };
});

test('a refused read shows the unavailable panel, not a count sentence', async ({page}) => {
  await page.goto('/castes/brahmin-bride', {waitUntil: 'load'});
  await expect(page.locator('[data-community-unavailable="true"]')).toBeVisible();
  const s = await sentences(page);
  expect(s.old, 'the sentence that hid the failure must be gone').toBe(false);
  expect(s.policy).toBe(false);
  expect(s.count).toBe(false);
  expect(s.zero).toBe(false);
});

test('a withheld count keeps its own sentence and no panel', async ({page}) => {
  await page.goto('/castes/reddy-bride', {waitUntil: 'load'});
  await expect(page.locator('[data-community-unavailable="true"]')).toHaveCount(0);
  const s = await sentences(page);
  expect(s.policy, 'a policy withholding is a true statement, not a failure').toBe(true);
  expect(s.old).toBe(false);
});

test('an answered read still prints the count', async ({page}) => {
  await page.goto('/castes/kapu-bride', {waitUntil: 'load'});
  await expect(page.locator('[data-community-unavailable="true"]')).toHaveCount(0);
  const s = await sentences(page);
  expect(s.count).toBe(true);
  expect(s.old).toBe(false);
});
