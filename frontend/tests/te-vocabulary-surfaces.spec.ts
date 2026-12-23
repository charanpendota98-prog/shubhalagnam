import {localeHref} from "./locale-href";
import {test,expect} from '@playwright/test';

/**
 * The three surfaces the register leftovers touched, rendered in a browser.
 *
 * Every assertion is on copy that renders without depending on data: a heading,
 * a static bullet, a footer line. That keeps the pass honest - if the new string
 * is not on the page, the test fails - and it keeps the stub small.
 */
const stubs = (page: any) => page.route('**/api/**', (r: any) => {
  const path = new URL(r.request().url()).pathname;
  if (path === '/api/auth/verify') return r.fulfill({json: {valid: true, tsap_id: 'SURFACE-OWNER'}});
  if (path.startsWith('/api/interest/inbox/')) return r.fulfill({json: {success: true, requests: [], total: 0}});
  if (path.startsWith('/api/interest/sent/')) return r.fulfill({json: {success: true, requests: [], total: 0}});
  if (path.startsWith('/api/credits/')) return r.fulfill({json: {success: true, available_credits: 3, buckets: []}});
  if (path.startsWith('/api/profile/')) return r.fulfill({json: {success: true, profile: {tsap_id: 'SURFACE-OWNER', full_name: 'Fictional Surface Owner', gender: 'Bride', dob: '1998-01-01', state: 'TS', district: 'Hyderabad'}, completeness_score: 80, missing_fields: []}});
  if (path.startsWith('/api/community/') || path.startsWith('/api/castes/')) return r.fulfill({json: {success: true, profiles: [], total: 0, community: {slug: 'reddy', name: 'Reddy'}, faq: []}});
  if (path.startsWith('/api/vendors')) return r.fulfill({json: {success: true, vendors: [], categories: [], packages: [], total: 0}});
  return r.fulfill({json: {success: true, items: [], rows: [], total: 0}});
});

// The banned words are read from docs/telugu-term-decisions.json rather than listed
// here, so the file is the source of truth and this spec is one of its readers. A term
// added there is enforced on these pages without editing this file, and a term removed
// there stops being enforced - which is the point of keeping one list.
const decisions = JSON.parse(
  require('node:fs').readFileSync(
    require('node:path').resolve(process.cwd(), '..', 'docs', 'telugu-term-decisions.json'),
    'utf8',
  ),
);
const GONE = (decisions.banned_telugu as string[]).map((word: string) => new RegExp(word));

for (const lang of ['te', 'en'] as const) {
  test(`caste page carries the chosen words ${lang} 390`, async ({page}) => {
    await page.setViewportSize({width: 390, height: 900});
    await page.addInitScript(l => localStorage.setItem('tsap_lang', l), lang);
    await stubs(page);
    await page.goto(localeHref('/castes/reddy-bride-hyderabad', lang));
    const body = page.locator('body');
    if (lang === 'te') {
      await expect(body).toContainText('ఈ సమాజం పేజీ ఎలా పనిచేస్తుంది?');
      await expect(body).toContainText('కుటుంబ, సమాజం / జాతక');
      for (const gone of GONE) await expect(body).not.toContainText(gone);
    } else {
      await expect(body).toContainText('How this community page works');
    }
  });

  test(`member digest carries the chosen words ${lang} 390`, async ({page}) => {
    await page.setViewportSize({width: 390, height: 900});
    await page.addInitScript((l) => {
      localStorage.setItem('tsap_lang', l);
      localStorage.setItem('tsap_id', 'SURFACE-OWNER');
    }, lang);
    await stubs(page);
    await page.goto(localeHref('/me', lang));
    const body = page.locator('body');
    if (lang === 'te') {
      await expect(body).toContainText('ప్రొఫైల్ searchలో కనిపిస్తోంది');
      await expect(body).toContainText('రిక్వెస్ట్');
      await expect(body).not.toContainText(/సెర్చ్/);
      await expect(body).not.toContainText(/అభ్యర్థన/);
    } else {
      await expect(body).toContainText('Profile is in public search');
    }
  });

  test(`vendor page carries the chosen words ${lang} 390`, async ({page}) => {
    await page.setViewportSize({width: 390, height: 900});
    await page.addInitScript(l => localStorage.setItem('tsap_lang', l), lang);
    await stubs(page);
    await page.goto(localeHref('/vendors', lang));
    const body = page.locator('body');
    if (lang === 'te') {
      await expect(body).toContainText('భద్రతను వెరిఫై చేయదు');
      await expect(body).not.toContainText(/ధృవీకర/);
    } else {
      await expect(body).toContainText('does not verify business identity, service quality, or safety');
    }
  });
}

test('pricing page names the free requests and the sign-up in one word 390', async ({page}) => {
  await page.setViewportSize({width: 390, height: 900});
  await page.addInitScript(() => localStorage.setItem('tsap_lang', 'te'));
  await stubs(page);
  await page.goto(localeHref('/pricing', 'te'));
  const body = page.locator('body');
  // The two sentences the 14 Dec deploy flagged: the noun is the settled term, not Latin.
  await expect(body).toContainText('ఉచిత నమోదుతో మొదటి 3 ఆసక్తి రిక్వెస్ట్‌లు పంపవచ్చు');
  await expect(body).toContainText('మొదటి 3 రిక్వెస్ట్‌లు ఉచితం');
  // The plan cards come from the catalogue response, so the fixture that answers it
  // must carry the same word as backend/interest.py.
  await expect(body).toContainText('5 రిక్వెస్ట్‌లు');
  // The count moved out of the price string, so the price is asserted where it
  // actually renders: the card header, keyed by data-plan-price. Two narrow facts,
  // neither reaching into the other's element.
  const trialCard = page.locator('[data-plan-price="99"]');
  await expect(trialCard).toHaveCount(1);
  await expect(trialCard).toContainText('₹99');
  await expect(body).not.toContainText('interest requests');
  for (const gone of GONE) await expect(body).not.toContainText(gone);
});

test('register page states the review gate and the request count in one word 390', async ({page}) => {
  await page.setViewportSize({width: 390, height: 900});
  await page.addInitScript(() => localStorage.setItem('tsap_lang', 'te'));
  await stubs(page);
  await page.goto(localeHref('/register', 'te'));
  const body = page.locator('body');
  await expect(body).toContainText('రివ్యూ చేసే వరకు ఏదీ బయటకు కనిపించదు');
  await expect(body).toContainText('మొదటి 3 ఆసక్తి రిక్వెస్ట్లు ఉచితం');
  await expect(body).not.toContainText('interest requests');
  for (const gone of GONE) await expect(body).not.toContainText(gone);
});

test('verification page names the review in one word 390', async ({page}) => {
  await page.setViewportSize({width: 390, height: 900});
  await page.addInitScript(() => {
    localStorage.setItem('tsap_lang', 'te');
    localStorage.setItem('tsap_id', 'SURFACE-OWNER');
  });
  await stubs(page);
  await page.goto(localeHref('/verify', 'te'));
  const body = page.locator('body');
  await expect(body).toContainText('ఫోటో రివ్యూ');
  await expect(body).toContainText('ప్రభుత్వ ID రివ్యూ');
  await expect(body).toContainText('సిబ్బంది రివ్యూ చేశారు');
  for (const gone of GONE) await expect(body).not.toContainText(gone);
});
