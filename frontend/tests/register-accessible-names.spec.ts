import {test,expect} from './fixtures/api-stub-guard';

/**
 * What a screen reader HEARS on each register route, not what the source says.
 *
 * The #823 commit that fixed the caste type asserts the referral input's aria-label as a
 * source expression and the height labels as source call shapes. Those prove the page
 * passes `te` through and that both branches exist in the file. They do not prove what the
 * accessibility tree carries on either route - a source-text assertion and an
 * accessible-name assertion are claims about different things.
 *
 * So these read the name the way an assistive technology gets it: getByRole resolves the
 * role and the computed accessible name from the accessibility tree. Reading aria-label
 * back off the element would be the same assertion as the source one, wearing a browser.
 *
 * Both directions are asserted on both routes: the name must be in this route's language,
 * and the other route's language must not be present. The second half is what fails when
 * the locale plumbing breaks, and a single-route spec could never fail on that bug.
 */
type Route = {path: string; lang: string; referral: string; height: string};

const ROUTES: Route[] = [
  {path: '/register', lang: 'te', referral: 'రెఫరల్ కోడ్', height: 'ఎత్తు'},
  {path: '/en/register', lang: 'en', referral: 'Referral code', height: 'Height'},
];

async function open(page: import('@playwright/test').Page, path: string) {
  // The page reads options from the API; stub it so the form renders without a backend.
  await page.route('**/api/**', (route) => route.fulfill({json: {success: true, items: [], plans: [], banners: [], offers: []}}));
  await page.goto(path, {waitUntil: 'load'});
}

for (const route of ROUTES) {
  const other = ROUTES.find((r) => r.lang !== route.lang)!;

  test(`${route.lang}: the referral input's accessible name is in this route's language`, async ({page}) => {
    await open(page, route.path);

    // Role and name from the accessibility tree, which is what getByRole matches.
    const named = page.getByRole('textbox', {name: route.referral, exact: false});
    await expect(named).toHaveCount(1);

    // The name belongs to the referral input, not to some other textbox that happens to match.
    await expect(named).toHaveAttribute('name', /referral/i);

    // The other route's language must not be what a screen reader hears here. This is the
    // assertion that goes red when the locale plumbing breaks.
    await expect(page.getByRole('textbox', {name: other.referral, exact: false})).toHaveCount(0);
  });

  test(`${route.lang}: the height control's accessible name is in this route's language`, async ({page}) => {
    await open(page, route.path);

    const named = page.getByRole('combobox', {name: route.height, exact: false});
    await expect(named).toHaveCount(1);
    await expect(named).toHaveAttribute('name', 'quick-height');
    await expect(page.getByRole('combobox', {name: other.height, exact: false})).toHaveCount(0);
  });
}
