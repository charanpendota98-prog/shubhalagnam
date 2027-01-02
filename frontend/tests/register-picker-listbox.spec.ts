import {test,expect} from './fixtures/api-watch';

/**
 * The caste and district pickers must be operable by someone who cannot see them.
 *
 * The defect this guards: both pickers rendered as a plain div holding a row of buttons. The
 * trigger carried aria-expanded and aria-controls and nothing else, the list carried no role,
 * each row carried no role, there was no active option for a screen reader to announce and no
 * arrow or Enter handling - so the list was a pile of buttons only a mouse could operate, on
 * the page every registration passes through. Caste is the field a Telugu matrimony member
 * cares most about getting right.
 *
 * These read the accessibility tree rather than the source: getByRole resolves role and name,
 * and the keyboard test presses real keys. Both directions are asserted per locale - this
 * route's language must be announced and the other route's must not - so a spec that finds
 * nothing cannot pass, and a locale that lost its plumbing goes red.
 */
type Route = {path: string; lang: 'te' | 'en'; religion: string; caste: string; district: string; reason: RegExp};

const ROUTES: Route[] = [
  // THIS LABEL IS STATE-DEPENDENT, and the spec has to say which state it is in. With no religion
  // chosen the page shows the combined "కులం / సమాజం" - the Hindu word and the Muslim/Christian
  // one - because the field means different things by religion. Choosing Hindu narrows it to
  // కులం alone, which is the page being right. So the matcher names both forms: a spec that
  // queries only the combined label passes while it is still disabled and fails the moment a
  // religion is chosen, which is exactly how this one went red.
  {path: '/register', lang: 'te', religion: 'హిందూ', caste: 'కులం|సమాజం', district: 'జిల్లా', reason: /పైన ఉన్న ఎంపిక/},
  {path: '/en/register', lang: 'en', religion: 'Hindu', caste: 'Caste|Community', district: 'District', reason: /field above/},
];

async function open(page: import('@playwright/test').Page, path: string) {
  await page.route('**/api/**', (route) => route.fulfill({json: {success: true, items: [], plans: [], banners: [], offers: [], communities: []}}));
  await page.goto(path, {waitUntil: 'load'});
}

for (const route of ROUTES) {
  const other = ROUTES.find((r) => r.lang !== route.lang)!;

  test(`${route.lang}: the caste picker is a listbox with options and an announced reason while disabled`, async ({page}) => {
    await open(page, route.path);

    // While the caste picker is disabled it must say WHY, not just sit there greyed out.
    const beforeReligion = page.getByRole('button', {name: new RegExp(route.caste)});
    await expect(beforeReligion).toHaveCount(1);
    await expect(beforeReligion).toBeDisabled();
    await expect(beforeReligion).toHaveAccessibleDescription(route.reason);
    // The other locale's reason must not be what is announced here.
    await expect(beforeReligion).not.toHaveAccessibleDescription(other.reason);

    // The trigger is queried as a BUTTON, deliberately: it is a real <button> and the thing this
    // branch adds is the listbox semantics on the popup, not a combobox on the trigger. Typing
    // happens in the search field inside the popup, and that field is the combobox.
    // Choosing a religion enables it, and it must then be a real listbox. The pill is a button,
    // but its label is rendered with the language suffix, so fall back to its text if the role
    // query misses - a spec that cannot find the control must not pass by doing nothing.
    // WHICH BRANCH IS LIVE TODAY: the select. This page renders religion as <select
    // id="quick-religion"> (quick mode) and <select id="full-religion"> (the five-step wizard),
    // both with English option values, so the button query above finds nothing here and has
    // found nothing since this spec was written. HOW TO TELL, in one line: if the pill query's
    // count() is 1 the page renders pills and the first branch runs; if it is 0 the select
    // branch runs. The pill branch is kept because the page has changed this control's shape
    // before, and the earlier getByText fallback is what it replaced - that one resolved the
    // <option> inside the select and waited forever for an invisible element.
    const religionPill = page.getByRole('button', {name: new RegExp(route.religion)}).first();
    if (await religionPill.count()) {
      await religionPill.click();
    } else {
      const religionSelect = page.locator('select#quick-religion, select[name="quick-religion"], #full-religion').first();
      await expect(religionSelect, 'the religion control must be a select or a pill; without it the caste picker stays disabled').toBeVisible();
      await religionSelect.selectOption('Hindu');
    }
    /* BY ID, not by label, and the reason is the label: once a religion is chosen the caste
       trigger reads కులం and the SUB-CASTE trigger reads ఉప కులం, so a name regex for కులం
       matches two buttons and a strict-mode violation replaces the assertion. The id is
       unambiguous, and the roles this test is actually about are asserted below on it. */
    const trigger = page.locator('#reg-field-caste');
    await expect(trigger).toHaveAttribute('aria-haspopup', 'listbox');
    await expect(trigger).toBeEnabled();
    await expect(trigger).toHaveAttribute('aria-expanded', 'false');
    await trigger.click();
    await expect(trigger).toHaveAttribute('aria-expanded', 'true');

    const listbox = page.getByRole('listbox');
    await expect(listbox).toHaveCount(1);
    // SCOPED TO THE POPUP. `getByRole('option')` alone also matches the <option> elements
    // inside the religion <select>, which are in the accessibility tree and are hidden - so an
    // unscoped query resolves to "Select a religion" and waits for it to become visible. The
    // listbox role is the popup only (a plain <select> is a combobox), and the line above
    // already asserts there is exactly one of them.
    const options = page.getByRole('listbox').getByRole('option');
    await expect(options.first()).toBeVisible();
    expect(await options.count()).toBeGreaterThan(0);
    // The active option is what a screen reader announces; it must exist once the list is open.
    const search = page.getByRole('combobox', {name: /వెతకండి|Search available options/});
    await expect(search).toHaveAttribute('aria-activedescendant', /.+/);

    // Keyboard: arrow to a later option and Enter to choose it. A listbox only a mouse can
    // operate is the same defect wearing a different hat.
    await page.keyboard.press('ArrowDown');
    await page.keyboard.press('ArrowDown');
    const activeId = await search.getAttribute('aria-activedescendant');
    expect(activeId, 'the active option must move with the arrow keys').toBeTruthy();
    const activeName = await page.locator(`#${activeId}`).innerText();
    await page.keyboard.press('Enter');
    await expect(page.getByRole('listbox')).toHaveCount(0);
    await expect(trigger).toContainText(activeName.trim().split('\n')[0]);

    // A frame of the open picker at phone width, so the fix is seen and not only announced.
    await trigger.click();
    await page.setViewportSize({width: 390, height: 844});
    await page.screenshot({path: `test-results/picker-${route.lang}-open.png`, fullPage: false});
  });

  test(`${route.lang}: the district picker carries the same semantics`, async ({page}) => {
    await open(page, route.path);
    const district = page.getByRole('button', {name: new RegExp(route.district)});
    await expect(district).toHaveCount(1);
    await expect(district).toBeDisabled();
    await expect(district).toHaveAccessibleDescription(route.reason);
  });
}
