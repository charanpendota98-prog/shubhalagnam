import {test,expect} from '@playwright/test';
import {localeHref} from "./locale-href";

/**
 * /search is the profile-ID lookup landing page, and until this file nothing in
 * the gate opened it: no spec in tests/ referenced #profile-search-id-control or
 * the "Open profile" button. The deleted tests/discovery-navigation-preview and
 * tests/discovery-utilities-preview both walked it and both were removed on
 * 2026-12-16 as review-artifact drivers, which took the only coverage with them.
 *
 * Why this is in the gate and not in a note: the stray-whitespace case is the one
 * that catches a real defect. A member pastes an ID from WhatsApp with a leading
 * space; if the page sends it through unnormalised the profile route 404s and the
 * member sees "not found" for a profile that exists. The assertion that the URL
 * ends at /search/MV-FICTIONAL-A fails on that, and the second test fails if the
 * page ever starts sending the raw value.
 *
 * English only for this first pass. The deleted spec ran both locales; a Telugu
 * variant of the same assertion is a separate decision (see #547: a Telugu
 * locator can pin copy the page never served).
 */

const OWNER = 'CHECK-OWNER';
const MEMBER = 'MV-FICTIONAL-A';

async function setup(page: import('@playwright/test').Page, lookups: string[]) {
  await page.addInitScript((owner) => {
    localStorage.setItem('tsap_id', owner);
    localStorage.setItem('tsap_lang', 'en');
  }, OWNER);
  await page.route('**/api/**', (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path === '/api/auth/verify') return route.fulfill({json: {valid: true, tsap_id: OWNER}});
    if (path.startsWith('/api/search/')) {
      lookups.push(path.slice('/api/search/'.length));
      return route.fulfill({json: {profile: {tsap_id: MEMBER, full_name: 'Fictional member A', age: 29, photo_private: true}, quality: {percent: 20}}});
    }
    return route.fulfill({json: {items: [], profiles: [], rows: [], total: 0, success: true}});
  });
}

test('a pasted profile ID with stray whitespace opens that profile', async ({page}) => {
  const lookups: string[] = [];
  await setup(page, lookups);
  await page.goto(localeHref('/search', 'en'));
  await expect(page.locator('#profile-search-id-control')).toHaveCount(1);
  await page.locator('#profile-search-id-control').fill(`  ${MEMBER.toLowerCase()}  `);
  await page.getByRole('button', {name: 'Open profile', exact: true}).click();
  await expect(page).toHaveURL(new RegExp(`/search/${MEMBER}$`));
  // The ID that reached the backend is the normalised one, not the pasted one.
  expect(lookups, 'the lookup must trim and upper-case the ID before it is sent').toEqual([MEMBER]);
  await expect(page.getByRole('heading', {name: /Fictional/})).toBeVisible();
});

test('the lookup page offers the matches route', async ({page}) => {
  const lookups: string[] = [];
  await setup(page, lookups);
  await page.goto(localeHref('/search', 'en'));
  await page.getByRole('link', {name: 'Browse matches', exact: true}).click();
  await expect(page).toHaveURL(/\/matches$/);
});
