import {test,expect} from './fixtures/api-watch';
import {describedByTexts} from './helpers/described-by.mjs';
import {waitForRegisterReady} from './helpers/register-ready';

/**
 * The validation summary must be a way in, not a wall.
 *
 * Measured on live 5d9cb96f at 390: an empty submit marks fifteen fields aria-invalid and
 * renders a role="alert" summary 698px tall in an 844px viewport (837px at 320, 956px at
 * 200% text), with the first field needing attention at y=1062 after the scroll. The alert
 * took focus on submit, which is right, and then offered nothing: its items were bullet
 * characters in one run of text, with zero anchors, buttons, list items or fragments. A
 * keyboard user who landed on the alert could only tab the whole form.
 *
 * The fix makes every line an anchor to its field's id whose activation moves focus to the
 * control. This spec is the rendered proof: a fake document proves the helper, and only a
 * real page proves the page.
 */
// The summary is located by STRUCTURE, not by copy: it is the alert that carries the
// per-field links. Its heading states a count and is expected to be reworded; when that
// happens exactly one test must fail - the wording test in register-summary-links.spec.ts -
// not every behavioural assertion that mentions the summary.
const summaryAlert = (page: import('@playwright/test').Page) =>
  page.getByRole('alert').filter({has: page.locator('[data-summary-field]')});
/**
 * The number of fields an empty submit marks invalid is READ FROM THE PAGE, not written
 * down here. An absolute number in a test is the same defect as a wording constant: it
 * fails on a form change that is correct, and the fix is always to bump the number rather
 * than to look. What the summary must satisfy is the RELATION - one line per invalid field,
 * none dropped - so the count comes from the page and is compared with itself.
 *
 * An earlier version of this comment said the page's fifteen was the stale side and the
 * summary's sixteen was right. It was backwards, and it is worth keeping the correction
 * here: the page marked fifteen because the photo control was never marked invalid at all,
 * and the summary was right to name sixteen. A count that disagrees with a list cannot say
 * which side is wrong; only the source can, and the source said the page.
 */
async function invalidCount(page: import('@playwright/test').Page) {
  return page.evaluate(() => document.querySelectorAll('[aria-invalid="true"]').length);
}

/**
 * The fields an empty submit must name, by the key each summary line carries. A COUNT is not
 * an assertion: "more than zero, and links equal invalid" passes on a form that marks one
 * field invalid, because one equals one. This list fails with the name of the field that
 * went missing - "the summary no longer mentions the photo" is a red someone can act on -
 * and it survives the form gaining a seventeenth field, which a hard-coded count never does.
 */
const EXPECTED_FIELDS = [
  "gender",         // bride / groom
  "full_name",
  "dob",
  "religion",
  "caste",          // community, named per religion on the page
  "height",
  "marital_status",
  "family_type",
  "about_myself",
  "expectations",
  "state",
  "district",
  "phone",
  "password",
  "photo",
  "consent",        // the quick path's consent confirmation
];

async function submitEmpty(page: import('@playwright/test').Page, path: string) {
  await page.route('**/api/**', (route) => route.fulfill({json: {success: true, items: [], plans: [], banners: [], offers: []}}));
  await page.goto(path, {waitUntil: 'load'});
  // THE PAGE SAYS WHEN ITS HANDLERS ARE ATTACHED. A click before hydration is a silent
  // no-op: nothing happens, nothing errors, and a spec asserting something already true on
  // load reports that the page works when the click never happened. This spec went red on
  // #1012's gate exactly this way - "Create my profile" clicked, ten seconds of nothing, and
  // the error context showed a fully painted form with no validation state at all.
  await waitForRegisterReady(page);
  await page.getByRole('button', {name: /నా ప్రొఫైల్ సృష్టించండి|Create my profile/}).first().click();
  const alert = summaryAlert(page);
  await expect(alert).toBeVisible();
  return alert;
}

for (const [path, locale] of [['/register', 'te'], ['/en/register', 'en']] as const) {
  test(`${locale}: the summary names every field an empty submit invalidates, and links each one`, async ({page}) => {
    const alert = await submitEmpty(page, path);

    const counts = await page.evaluate(() => ({
      invalid: document.querySelectorAll('[aria-invalid="true"]').length,
      links: Array.from(document.querySelectorAll('[role="alert"] a[data-summary-field]')).length,
    }));
    // Two assertions, and they answer different questions.
    // 1. THE NAMED SET: every field an empty submit invalidates is named in the summary, and
    //    nothing else is. This is what fails with a field's name when one stops being reported.
    const named = await page.evaluate(() =>
      Array.from(document.querySelectorAll('[role="alert"] a[data-summary-field]')).map((a) =>
        a.getAttribute('data-summary-field'),
      ),
    );
    const missing = EXPECTED_FIELDS.filter((f) => !named.includes(f));
    const unexpected = named.filter((f) => f === null || !EXPECTED_FIELDS.includes(f));
    expect({missing, unexpected}, 'the summary must name every field an empty submit invalidates, and nothing else').toEqual({
      missing: [],
      unexpected: [],
    });
    // 2. THE RELATION: one line per invalid field, so a line that is rendered but not linked,
    //    or a field marked invalid with no line, still fails. The count itself is the page's.
    expect(counts.links).toBe(counts.invalid);
    await expect(alert.locator('a[data-summary-field]')).toHaveCount(counts.invalid);
  });

  test(`${locale}: activating a summary link moves focus to that field's control`, async ({page}) => {
    const alert = await submitEmpty(page, path);
    const first = alert.locator('a[data-summary-field]').first();
    const field = await first.getAttribute('data-summary-field');
    expect(field).toBeTruthy();

    await first.click();

    // Identity, not position: the focused element must be the control that this line's
    // own error text describes, i.e. the field the line names.
    const moved = await page.evaluate((wanted) => {
      const active = document.activeElement as HTMLElement | null;
      if (!active) return {ok: false, why: 'nothing focused'};
      const describedBy = (active.getAttribute('aria-describedby') || '').trim();
      const errorEl = describedBy ? document.getElementById(describedBy) : null;
      const summaryLink = document.querySelector(`[role="alert"] a[data-summary-field="${wanted}"]`);
      return {
        ok: Boolean(errorEl) && Boolean(summaryLink) && (summaryLink!.textContent || '').includes((errorEl!.textContent || '').trim()),
        focusedId: active.id || null,
        describedBy,
        activeTag: active.tagName,
      };
    }, field);
    expect(moved.ok, JSON.stringify(moved)).toBe(true);
    expect(moved.focusedId).not.toBeNull();
  });

  test(`${locale}: the first summary link is reachable by Tab from the focused alert`, async ({page}) => {
    await submitEmpty(page, path);
    // The page focuses the alert on submit; that is the position a keyboard user is in.
    await expect.poll(async () => page.evaluate(() => (document.activeElement as HTMLElement | null)?.getAttribute('role'))).toBe('alert');
    // REACHABILITY, not a fixed count: the list is a focusable scroll region now, so the
    // first link is one press further than it was. A sequence assertion survives the next
    // region being added; a hard-coded "press Tab once" does not, which is what broke here.
    let presses: number | null = null;
    for (let i = 1; i <= 3; i += 1) {
      await page.keyboard.press('Tab');
      const onFirstLink = await page.evaluate(() => {
        const links = Array.from(document.querySelectorAll('[role="alert"] a[data-summary-field]'));
        return document.activeElement === links[0];
      });
      if (onFirstLink) { presses = i; break; }
    }
    expect(presses, 'the first summary link must be reachable by Tab from the alert, within 3 presses').not.toBeNull();
  });

  test(`${locale}: the summary line and the field's own error are the same string`, async ({page}) => {
    const alert = await submitEmpty(page, path);
    // The description resolver is shared with register-summary-census.spec.ts and unit-tested
    // in scripts/described-by.test.mjs. Resolving aria-describedby by hand in two files is how
    // the two-id case went unseen in both of them at once.
    const rows = await page.evaluate(() =>
      Array.from(document.querySelectorAll('[role="alert"] a[data-summary-field]')).map((link) => ({
        field: link.getAttribute('data-summary-field') || '',
        line: (link.textContent || '').replace(/^•\s*/, '').trim(),
      })),
    );
    // The ATTRIBUTE, not the control's own id: the date-of-birth control carries
    // aria-describedby and has no id, and keying on the id silently skipped it.
    const controlDescriptions = await page.evaluate(() =>
      Array.from(document.querySelectorAll('[aria-invalid="true"]'))
        .map((el) => el.getAttribute('aria-describedby') || '')
        .filter(Boolean),
    );
    const descriptions: {attribute: string; texts: string[]}[] = [];
    for (const attribute of controlDescriptions) {
      descriptions.push({attribute, texts: await page.evaluate(describedByTexts, attribute)});
    }
    const pairs = rows.map((row) => ({
      ...row,
      matched: descriptions.some((control) => control.texts.some((text) => text === row.line)),
    }));
    expect(pairs.length).toBe(await invalidCount(page));
    const unmatched = pairs.filter((p) => !p.matched);
    // Drift is impossible only if the line IS the field's own error text; a second wording
    // that happens to read the same would pass today and fail the first time one is edited.
    expect(unmatched, `summary lines with no matching field error: ${JSON.stringify(unmatched, null, 2)}`).toEqual([]);
  });

  test(`${locale}: the photo line points at a visible control, not the hidden file input`, async ({page}) => {
    const alert = await submitEmpty(page, path);
    const link = alert.locator('a[data-summary-field="photo"]');
    await expect(link, 'an empty submit must name the photo').toHaveCount(1);

    // The photo field is a card holding two hidden file inputs and two visible buttons. The
    // defect this case exists for: the summary named "photo", the page never marked anything
    // invalid for it, and the link had nothing to move focus to that a member could see.
    const fileInputs = page.locator('#profile-photo-card input[type="file"]');
    expect(await fileInputs.count()).toBeGreaterThan(0);
    for (const input of await fileInputs.all()) await expect(input).toBeHidden();

    const picker = page.locator('#profile-photo-card button[aria-invalid="true"]');
    await expect(picker, 'the photo control the summary names must say it is invalid').toHaveCount(1);
    await expect(picker).toBeVisible();
    const describedBy = await picker.getAttribute('aria-describedby');
    expect(describedBy, 'the invalid photo control must be described by the error it shows').toBeTruthy();
    // One wording, not two: the description IS the summary line.
    const description = (await page.locator(`#${describedBy}`).textContent()) || '';
    const line = ((await link.textContent()) || '').replace(/^•\s*/, '');
    expect(description.trim()).toBe(line.trim());

    await link.click();
    const focused = await page.evaluate(() => {
      const active = document.activeElement as HTMLElement | null;
      if (!active) return null;
      return {
        tag: active.tagName.toLowerCase(),
        type: active.getAttribute('type'),
        inCard: Boolean(active.closest('#profile-photo-card')),
      };
    });
    expect(focused, 'activating the photo line must move focus').not.toBeNull();
    expect(focused!.tag, 'focus must land on a button, not on the hidden input it opens').toBe('button');
    expect(focused!.type).not.toBe('file');
    expect(focused!.inCard, 'focus must stay inside the photo card').toBe(true);
  });
}

/**
 * The summary has to fit the screen, and the fields have to stay reachable.
 *
 * Measured on live 5d9cb96f before this fix: the alert was 698px tall in an 844px viewport
 * at 390, 837px at 320, 956px at 200% text, and after the scroll the first field needing
 * attention sat at y=1062 - with a phone keyboard open the visitor saw a list and no field.
 * The list is capped and scrolls inside itself now, and the heading states the count so a
 * compact list does not hide how much is wrong.
 */
const VIEWPORTS: Array<[number, string]> = [[390, "390"], [320, "320"]];

for (const [width, label] of VIEWPORTS) {
  test(`${label}: the summary fits the viewport and the first field is on screen`, async ({page}) => {
    await page.setViewportSize({width, height: 844});
    const alert = await submitEmpty(page, '/register');
    // The heading states the count, so it must state the page's own count, whatever it is.
    await expect(alert).toContainText(String(await invalidCount(page)));

    const m = await page.evaluate(() => {
      const alertEl = document.querySelector<HTMLElement>('[role="alert"]')!;
      const list = document.querySelector<HTMLElement>('[data-error-list]');
      const firstInvalid = document.querySelector<HTMLElement>('[aria-invalid="true"]');
      return {
        alertHeight: alertEl.getBoundingClientRect().height,
        viewport: window.innerHeight,
        listClientHeight: list?.clientHeight ?? 0,
        listScrollHeight: list?.scrollHeight ?? 0,
        firstFieldTop: firstInvalid?.getBoundingClientRect().top ?? Infinity,
      };
    });
    // The list scrolls rather than growing the alert past the screen.
    expect(m.listScrollHeight).toBeGreaterThan(0);
    expect(m.alertHeight).toBeLessThan(m.viewport * 0.6);
    // And the field the member has to fix is inside the viewport, not 1062px down it.
    expect(m.firstFieldTop).toBeLessThan(m.viewport);
  });
}

test("200% text: the summary still fits and the list still scrolls inside itself", async ({page}) => {
  await page.setViewportSize({width: 390, height: 844});
  await page.addStyleTag({content: "html { font-size: 200% !important; }"});
  const alert = await submitEmpty(page, '/register');
  await expect(alert).toContainText(String(await invalidCount(page)));
  const m = await page.evaluate(() => {
    const alertEl = document.querySelector<HTMLElement>('[role="alert"]')!;
    const list = document.querySelector<HTMLElement>('[data-error-list]');
    return {
      alertHeight: alertEl.getBoundingClientRect().height,
      viewport: window.innerHeight,
      scrolls: (list?.scrollHeight ?? 0) > (list?.clientHeight ?? 0),
      lines: document.querySelectorAll('[role="alert"] a[data-summary-field]').length,
      invalid: document.querySelectorAll('[aria-invalid="true"]').length,
    };
  });
  // Every line survives the zoom; the container scrolls instead of the page growing.
  expect(m.lines).toBe(m.invalid);
  expect(m.scrolls).toBe(true);
  expect(m.alertHeight).toBeLessThan(m.viewport * 0.75);
});

test("the alert is not a trap: Tab leaves the list and reaches the form", async ({page}) => {
  await page.setViewportSize({width: 390, height: 844});
  await submitEmpty(page, '/register');
  // THE BOUND IS COUNTED FROM THE PAGE, because "3 presses" measured a summary that no
  // longer exists: before the links and the scroll region, the alert held no focusable
  // element, so three presses left it. Now every one of them is a Tab stop - the region,
  // then one link per invalid field - so leaving takes that many presses plus one.
  // What the design promises is that focus LEAVES, not that it leaves quickly; a cap of the
  // page's own stop count still catches a real trap, and the count is printed when it fails.
  const stops = await page.evaluate(() => {
    const alert = document.querySelector('[role="alert"]')!;
    return alert.querySelectorAll('a[href],button,input,select,textarea,[tabindex]:not([tabindex="-1"])').length;
  });
  expect(stops, 'the alert must have Tab stops of its own, or this test measures nothing').toBeGreaterThan(0);
  let left = false;
  for (let i = 0; i < stops + 1 && !left; i += 1) {
    await page.keyboard.press('Tab');
    left = await page.evaluate(() => !document.activeElement?.closest('[role="alert"]'));
  }
  expect(left, `focus must leave the alert within ${stops + 1} presses (its ${stops} Tab stops plus one)`).toBe(true);
});

test("the capped list shows that it is longer than the box", async ({page}) => {
  await page.setViewportSize({width: 390, height: 844});
  await submitEmpty(page, '/register');
  const shape = await page.evaluate(() => {
    const list = document.querySelector<HTMLElement>('[data-error-list]')!;
    const fade = list.parentElement?.querySelector('[aria-hidden="true"].pointer-events-none');
    return {
      overflows: list.scrollHeight > list.clientHeight + 1,
      fadePresent: Boolean(fade),
      fadeAriaHidden: fade?.getAttribute('aria-hidden') === 'true',
    };
  });
  // Fifteen lines in a 34vh box always overflow at this size, so the fade must be there -
  // and it must be drawn only because of that, which the unit test pins on the source.
  expect(shape.overflows).toBe(true);
  expect(shape.fadePresent).toBe(true);
  expect(shape.fadeAriaHidden).toBe(true);
});

/**
 * THE ONE TEST THAT PINS THE WORDING, and the only test in this repository that should
 * fail when the summary heading is reworded.
 *
 * Everything else in this file, and every other spec that needs the summary, finds it by
 * structure (role="alert" carrying the per-field links) rather than by its first line.
 * That separation is deliberate: a copy change must break exactly one test whose name says
 * it is about the wording, not seventeen behavioural assertions that then read as "the
 * summary is missing" and get "fixed" by updating a constant.
 *
 * If this fails because the heading changed on purpose, update THIS test and leave the
 * others alone. If it fails and nobody reworded anything, the heading lost its count.
 */
test("the summary heading wording is pinned: it states how many details need attention", async ({page}) => {
  await submitEmpty(page, '/en/register');
  const alert = summaryAlert(page);
  await expect(alert).toBeVisible();
  // The heading is the first line of the alert and states the count in words.
  await expect(alert).toContainText(/[0-9]+ details need attention:/);
});
