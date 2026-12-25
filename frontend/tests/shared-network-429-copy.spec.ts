import {test,expect} from '@playwright/test';
import {localeHref} from './locale-href';

/**
 * A 429 the member can read.
 *
 * Two defects, one screen. Both were live: the generic 429 is keyed on the client
 * ADDRESS (in India one public IPv4 is shared by a family, an office, a hostel or a
 * carrier CGNAT), so a member who made ONE request was told they were the one going
 * too fast; and the same 429 carried only message_telugu, so English mode picked the
 * error code out of the payload and the page said exactly `rate_limited`.
 *
 * THE PAYLOAD BELOW IS THE BACKEND'S OWN BODY, not an invention. The sentences are
 * pinned here on purpose: backend/test_network_limit_truth.py asserts the API emits
 * the same properties, so changing the copy on one side turns the other side red and
 * the two move together.
 *
 * Deterministic without a backend: the route is fulfilled, so there is no bucket to
 * spend and no clock to race. What that means honestly: this spec proves what the
 * screen does with the payload the API sends. That the API sends it is the backend
 * suite's assertion, and neither instrument covers the other's half.
 */

const SHARED_EN = "Too many requests from this network right now. This limit is shared by everyone on the same internet connection, so someone else may have used it. Try again in 60 seconds.";
const SHARED_TE = "ఈ నెట్‌వర్క్ నుంచి ఇప్పుడు రిక్వెస్ట్‌లు చాలా ఎక్కువగా వెళ్తున్నాయి. ఈ పరిమితి ఒకే ఇంటర్నెట్ కనెక్షన్ వాడే అందరికీ కలిపి ఉంటుంది. మీరు కాకుండా మరొకరు వాడి ఉండొచ్చు. 60 సెకన్ల తర్వాత మళ్లీ ప్రయత్నించండి.";

/** The envelope hardening.too_many() builds for an address-keyed bucket. */
const RATE_LIMITED = {
  success: false,
  error: "rate_limited",
  limit: 20,
  window_seconds: 60,
  retry_after: 60,
  message_en: SHARED_EN,
  message_telugu: SHARED_TE,
  help_telugu: "స్పామ్ ఆపడానికి ఇది పెట్టాం — కొంచెం ఆగి మళ్లీ ప్రయత్నించండి.",
  help_en: "This is anti-spam protection. Wait a moment and try again.",
};

/** The same refusal BEFORE the fix: no message_en, and an accusing Telugu line. */
const OLD_RATE_LIMITED = {
  success: false,
  error: "rate_limited",
  limit: 20,
  window_seconds: 60,
  retry_after: 60,
  message_telugu: "చాలా fast గా try చేస్తున్నారు — 60 sec తర్వాత మళ్లీ try చెయ్యండి",
  help_telugu: "Anti-spam protection — కొంచెం ఆగి మళ్లీ try చెయ్యండి.",
};

async function openProfile(page: import('@playwright/test').Page, lang: 'en' | 'te', body: unknown, status = 429) {
  await page.setViewportSize({ width: 390, height: 1000 });
  await page.route('**/api/**', (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path.startsWith('/api/search/')) return route.fulfill({ status, json: body as object });
    return route.fulfill({ json: { success: true, items: [], saved: [], profiles: [] } });
  });
  await page.goto(localeHref('/search/MV-1234', lang));
  const heading = page.locator('h1.profile-error-heading');
  await expect(heading).toBeVisible();
  return heading;
}

for (const lang of ['en', 'te'] as const) {
  test(`the 429 a member reads says the limit is shared (${lang})`, async ({ page }) => {
    const heading = await openProfile(page, lang, RATE_LIMITED);
    const text = (await heading.textContent()) || "";

    // (a) a machine code never reaches the screen
    expect(text).not.toContain('rate_limited');

    // (b) the sentence is about the shared connection, not about the reader
    if (lang === 'en') {
      expect(text).toContain('shared by everyone on the same internet connection');
      expect(text).not.toMatch(/you (are|were) (trying|going) too fast/i);
    } else {
      expect(text).toContain('ఈ నెట్‌వర్క్ నుంచి');
      expect(text).toContain('కలిపి ఉంటుంది');
      // no Latin gloss inside Telugu copy: the old line said "fast" and "try"
      expect(text).not.toMatch(/[A-Za-z]/);
      expect(text).not.toContain('fast గా try');
    }
  });
}

test('an English 429 with no message_en shows a sentence, never the error code', async ({ page }) => {
  // The frontend's own guard, proved on its own: this payload is what the API sent
  // before the fix, so the screen must fall back to a real sentence rather than
  // printing the code. Without the guard in src/lib/api.ts this assertion fails.
  const heading = await openProfile(page, 'en', OLD_RATE_LIMITED);
  const text = (await heading.textContent()) || "";
  expect(text).not.toContain('rate_limited');
  expect(text.length).toBeGreaterThan(20);
  expect(text).toContain('Too many requests');
});

test('the heading is the API answer, not a blank page (positive control)', async ({ page }) => {
  // If the profile error never rendered, every assertion above would pass on an
  // empty string. This proves the same heading carries a different real answer.
  const heading = await openProfile(page, 'en', { success: false, error: 'not_found' }, 404);
  const text = (await heading.textContent()) || "";
  expect(text).toContain('Profile ID not found');
  expect(text).not.toContain('rate_limited');
});
