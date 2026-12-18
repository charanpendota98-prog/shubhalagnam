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

const GONE = [/కమ్యూనిటీ/, /సెర్చ్/, /అభ్యర్థన/, /ధృవీకర/, /సమీక్ష/, /శోధన/, /మొబైల్/];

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
      await expect(body).toContainText('ప్రొఫైల్ వెతుకుడులో కనిపిస్తోంది');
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
  await expect(body).toContainText('రివ్యూ చేసే వరకు ఏదీ publish కాదు');
  await expect(body).toContainText('మొదటి 3 ఆసక్తి రిక్వెస్ట్లు ఉచితం');
  await expect(body).not.toContainText('interest requests');
  for (const gone of GONE) await expect(body).not.toContainText(gone);
});

/**
 * Tier 1: the money and member-promise pages.
 *
 * Each row pins one sentence that renders without depending on data. The Telugu
 * surface must carry that sentence and must not carry the English sentence that
 * stands in the same place. English product terms these pages legitimately use
 * (GST, DPDP Act, WhatsApp, Profile ID inside a Telugu sentence) are not policed
 * here: the assertion names one sentence, not a language, so it cannot pass by
 * being vague.
 */
const TIER_ONE: Array<{route: string; te: string; en: string; session?: boolean}> = [
  {route: '/refund', te: '5. GST, ఇన్వాయిస్‌లు & రసీదులు', en: '5. GST, invoices & receipts'},
  {route: '/terms', te: '2. ఎవరు join అవ్వచ్చు (Eligibility)', en: '2. Eligibility (who can join)'},
  {route: '/privacy', te: '7. ఎంత కాలం store చేస్తాం', en: '7. How long we store (retention)'},
  {route: '/data-rights', te: 'మీ డేటా మీద మీకు ఉన్న హక్కులు', en: 'What you can ask us to do with your data'},
  {route: '/data-deletion', te: 'తొలగింపు ఏమి చేస్తుంది, ఏమి చేయదు', en: 'What deletion does, and what it does not'},
  {route: '/safety', te: 'ఎవరిని రిపోర్ట్ చేయాలి — ప్రొఫైల్ ID ఇవ్వండి', en: 'Whom to report — enter Profile ID'},
  {route: '/matches', te: 'ఈ వెతుకుడును సేవ్ చేయండి', en: 'Save this search', session: true},
  {route: '/shortlist', te: 'మీ షార్ట్‌లిస్ట్', en: 'Your shortlist', session: true},
  {route: '/search', te: 'సురక్షిత ప్రొఫైల్ వెతుకుడు', en: 'Secure profile lookup'},
  {route: '/compare', te: 'సంబంధాలను పక్కపక్కన పోల్చండి', en: 'Compare member profiles side by side'},
];

for (const surface of TIER_ONE) {
  test(`${surface.route} carries its own sentence in Telugu 390`, async ({page}) => {
    await page.setViewportSize({width: 390, height: 900});
    await page.addInitScript((owner: boolean) => {
      localStorage.setItem('tsap_lang', 'te');
      if (owner) localStorage.setItem('tsap_id', 'SURFACE-OWNER');
    }, Boolean(surface.session));
    await stubs(page);
    await page.goto(localeHref(surface.route, 'te'));
    const body = page.locator('body');
    await expect(body).toContainText(surface.te);
    await expect(body).not.toContainText(surface.en);
  });
}

test('requests plan cards name the credits and the period in one word 390', async ({page}) => {
  await page.setViewportSize({width: 390, height: 900});
  await page.addInitScript(() => {
    localStorage.setItem('tsap_lang', 'te');
    localStorage.setItem('tsap_id', 'SURFACE-OWNER');
  });
  await stubs(page);
  // The catalogue serves the Telugu bullets beside the English ones. Serving the
  // built-in fallback instead would hide the copy this guards, so the fixture
  // answers with the shape the real endpoint returns.
  await page.route('**/api/plans', (r) => r.fulfill({json: {success: true, plans: [
    {code: 'S_99', price: 99, profiles: 5, label: 'Sambandham', telugu: '5 ఆసక్తి రిక్వెస్ట్‌లు', badge: 'Entry',
     perks: ['5 interest requests', '30-day credit validity'],
     perksTe: ['5 ఆసక్తి రిక్వెస్ట్‌లు', 'క్రెడిట్ల గడువు 30 రోజులు']},
  ]}}));
  await page.goto(localeHref('/requests', 'te'));
  await page.getByRole('button', {name: /ప్లాన్లు, క్రెడిట్లు/}).click();
  const body = page.locator('body');
  await expect(body).toContainText('ఆసక్తి రిక్వెస్ట్‌లు');
  await expect(body).toContainText('క్రెడిట్ల గడువు 30 రోజులు');
  // The two English nouns this page carried through every copy pass.
  await expect(body).not.toContainText('interest requests');
  await expect(body).not.toContainText('validity');
});

test('bureau plan cards name the credits and the period in one word 390', async ({page}) => {
  await page.setViewportSize({width: 390, height: 900});
  await page.addInitScript(() => localStorage.setItem('tsap_lang', 'te'));
  await stubs(page);
  await page.route('**/api/meta/home-stats', (r) => r.fulfill({json: {success: true, bureau: [
    {code: 'BUREAU_999', price: 999, profiles: 25, validity_days: 30, label: 'Bureau Starter',
     telugu: 'బ్యూరోల కోసం: 25 రిక్వెస్ట్‌లు', badge: 'Bureau/Agents',
     perks: ['25 interest requests', '30-day credit validity'],
     perksTe: ['25 రిక్వెస్ట్‌లు', 'క్రెడిట్ల గడువు 30 రోజులు']},
  ]}}));
  await page.goto(localeHref('/bureau', 'te'));
  const body = page.locator('body');
  await expect(body).toContainText('ఆసక్తి రిక్వెస్ట్‌లు');
  await expect(body).toContainText('రోజులపాటు చెల్లుబాటు');
  await expect(body).not.toContainText('interest requests');
  await expect(body).not.toContainText('validity');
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
