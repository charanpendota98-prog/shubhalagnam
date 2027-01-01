import {test,expect} from './fixtures/api-stub-guard';
import {localeHref} from './locale-href';

/**
 * One Contact click must spend one contact-access check, not two.
 *
 * QuickUnlockModal asks /api/unlock as soon as it opens for a target, and a
 * credit is money. A single click firing that request twice would take a credit
 * the member never asked to spend.
 *
 * Measured on main in a production build, one click already spends once in both
 * locales; the double fire seen earlier was the dev server running effects twice
 * in development, not shipped behaviour. This test exists so that a change which
 * does introduce a second spend in a real build fails here rather than in a
 * member's account. It must run against a production build (VISUAL_PRODUCTION=1,
 * which is how the CI shards run it); under `next dev` React runs effects twice
 * and the count is 2 by design.
 *
 * A member who closes and reopens, or retries after a real failure, must still
 * spend when they choose to, so the assertion is per click, not per session.
 */
for (const lang of ['te', 'en'] as const) test(`one contact click spends one unlock ${lang}`, async ({page}) => {
  let unlocks = 0;
  await page.addInitScript(() => localStorage.setItem('tsap_id', 'SYN-STATE'));
  await page.route('**/api/**', r => {
    const p = new URL(r.request().url()).pathname;
    if (p === '/api/search') return r.fulfill({json:{results:[{tsap_id:'SYN-TARGET',full_name:'Synthetic Target',age:28,caste:'Kapu',district:'Hyderabad'}],total:1,count:1,offset:0,limit:24}});
    if (p === '/api/unlock') { unlocks += 1; return r.fulfill({json:{success:false,reason:'consent_required'}}); }
    if (p === '/api/auth/verify') return r.fulfill({json:{success:true,valid:true,tsap_id:'SYN-STATE',items:[],saved:[],searches:[],plans:[],mode:'manual_upi'}});
    return r.fulfill({json:{success:true,rows:[],items:[],total:0}});
  });
  await page.setViewportSize({width: 1280, height: 900});
  await page.addInitScript(l => localStorage.setItem('tsap_lang', l), lang);
  await page.goto(localeHref('/matches', lang));
  await page.locator('.matches-profile-card')
    .getByRole('button', {name: lang === 'en' ? 'Contact' : 'సంప్రదింపు చేయండి', exact: true})
    .click();
  await expect.poll(() => unlocks, {timeout: 10_000}).toBeGreaterThan(0);
  // A duplicate fire would land within the same open, not minutes later.
  await page.waitForTimeout(1_500);
  expect(unlocks, `${lang}: one Contact click must spend one unlock`).toBe(1);
});

// The guard must not swallow a legitimate second spend: a different card in the
// same session is a different target and must still ask the backend.
test('a second card in the same session still spends once for itself', async ({page}) => {
  let unlocks = 0;
  const asked: string[] = [];
  await page.addInitScript(() => localStorage.setItem('tsap_id', 'SYN-STATE'));
  await page.route('**/api/**', r => {
    const p = new URL(r.request().url()).pathname;
    if (p === '/api/search') return r.fulfill({json:{results:[
      {tsap_id:'SYN-TARGET',full_name:'Synthetic One',age:28,caste:'Kapu',district:'Hyderabad'},
      {tsap_id:'SYN-TARGET2',full_name:'Synthetic Two',age:29,caste:'Kapu',district:'Hyderabad'},
    ],total:2,count:2,offset:0,limit:24}});
    if (p === '/api/unlock') {
      unlocks += 1;
      asked.push(String((r.request().postDataJSON() || {}).target_id || ''));
      return r.fulfill({json:{success:false,reason:'consent_required'}});
    }
    if (p === '/api/auth/verify') return r.fulfill({json:{success:true,valid:true,tsap_id:'SYN-STATE',items:[],saved:[],searches:[],plans:[],mode:'manual_upi'}});
    return r.fulfill({json:{success:true,rows:[],items:[],total:0}});
  });
  await page.setViewportSize({width: 1280, height: 900});
  await page.addInitScript(() => localStorage.setItem('tsap_lang', 'en'));
  await page.goto(localeHref('/matches', 'en'));
  const cards = page.locator('.matches-profile-card');
  await cards.nth(0).getByRole('button', {name: 'Contact', exact: true}).click();
  await expect.poll(() => unlocks, {timeout: 10_000}).toBe(1);
  await page.getByRole('button', {name: 'Close', exact: true}).dispatchEvent('click');
  await cards.nth(1).getByRole('button', {name: 'Contact', exact: true}).click();
  await expect.poll(() => unlocks, {timeout: 10_000}).toBe(2);
  await page.waitForTimeout(1_000);
  expect(unlocks).toBe(2);
  expect(asked).toEqual(['SYN-TARGET', 'SYN-TARGET2']);
});
