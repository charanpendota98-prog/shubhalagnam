import {test, expect} from '@playwright/test';

/**
 * A label that breaks mid-word means a width was chosen for one string in one locale.
 *
 * Measured on live 7ae5462a at 1280 and 1024, both locales, with a saved draft present: the
 * Resume button on /register renders "Resum" / "e" in English, and the Telugu labels break the
 * same way, because the draft notice shares a flex row with its two actions and shrinks them
 * below their own text. At 390 the notice is a column, so the phone was clean and every
 * clean-profile sweep missed it.
 *
 * So this is a rule rather than a list of buttons to check: inside the registration form, for
 * every visible button whose label is its own text, the longest single WORD in that label must
 * fit the box inside the button's padding, in the button's own font. A word that does not fit
 * has to break somewhere inside itself, which is the visible defect. Wrapping at a space is not
 * a violation - that is a layout choice - so this does not flag a long label that wraps cleanly.
 * The rule fails for a min-width, a max-width, a flex shrink or a fixed width, and it fails the
 * same way for a long string in any locale, which is why it is written against the words rather
 * than against the three buttons this defect happened to hit.
 *
 * Two refinements that came out of measuring the header on live, and both are in the rule:
 * the label is read with innerText, so a label span that is hidden at this width does not
 * count (the Help control is icon-only below 1366 and shows its word above it), and only a
 * label that is ALLOWED to wrap can break inside a word. A nowrap label that is wider than
 * its content box does not break - it paints into the padding, and the header's language
 * switch does exactly that with "English" (41.04 needed, 39 of content box, 53 of button, no
 * clipping and no second line). That is overflow, not a broken word, and it is a different
 * defect with a different fix, so this rule stays out of it.
 *
 * The scope is the registration form and its notices. The shared header's controls (the
 * language switch and the Help launcher) are measured the same way and both are short of their
 * own labels on live, but they belong to their own patches and their own todo items, so this
 * spec does not turn green or red on them.
 */

const DRAFT_KEY = 'shubhalagnam_reg_draft_v6';

const WIDTHS = [390, 1024, 1280];
const LOCALES: {path: string; name: string}[] = [
  {path: '/register', name: 'te'},
  {path: '/en/register', name: 'en'},
];

async function openWithDraft(page: import('@playwright/test').Page, path: string) {
  await page.route('**/api/**', (route) =>
    route.fulfill({json: {success: true, items: [], plans: [], banners: [], offers: []}}),
  );
  await page.addInitScript((key) => {
    try {
      localStorage.setItem(key, JSON.stringify({data: {full_name: 'Test Person'}, step: 1, savedAt: '10:08 pm'}));
    } catch {
      /* storage is optional in some profiles */
    }
  }, DRAFT_KEY);
  await page.goto(path, {waitUntil: 'domcontentloaded'});
}

/** Buttons whose own longest word does not fit the box inside their padding. */
async function wordsThatCannotFit(page: import('@playwright/test').Page) {
  return page.evaluate(() => {
    const canvas = document.createElement('canvas');
    const ctx = canvas.getContext('2d');
    const out: {label: string; word: string; needed: number; available: number}[] = [];
    const scope = document.querySelector('main') || document.body;
    for (const btn of Array.from(scope.querySelectorAll('button'))) {
      const cs = getComputedStyle(btn);
      if (cs.display === 'none' || cs.visibility === 'hidden' || cs.opacity === '0') continue;
      const box = btn.getBoundingClientRect();
      if (box.width < 1 || box.height < 1) continue;
      if (btn.querySelector('button, input, select, textarea')) continue;
      const label = (btn.innerText || '').replace(/\s+/g, ' ').trim();
      if (!label) continue;
      if (!/^(normal|break-spaces)$/.test(cs.whiteSpace)) continue;
      ctx!.font = `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
      const available =
        btn.clientWidth - parseFloat(cs.paddingLeft || '0') - parseFloat(cs.paddingRight || '0');
      for (const word of label.split(' ')) {
        const needed = ctx!.measureText(word).width;
        if (available + 0.5 < needed) {
          out.push({label: label.slice(0, 40), word, needed: Math.round(needed * 100) / 100, available: Math.round(available * 100) / 100});
        }
      }
    }
    return out;
  });
}

for (const width of WIDTHS) {
  for (const locale of LOCALES) {
    test(`${locale.name} at ${width}: no button label breaks a word inside itself`, async ({page}) => {
      await page.setViewportSize({width, height: 900});
      await openWithDraft(page, locale.path);
      // The notice only exists once a draft is found, and the two actions only exist with it.
      await page
        .getByRole('button', {name: locale.name === 'en' ? /^Resume$/ : /^కొనసాగించండి$/})
        .waitFor({state: 'visible', timeout: 30000});
      expect(await wordsThatCannotFit(page)).toEqual([]);
    });
  }
}

/**
 * The other half of the same defect, and it needs its own rule rather than a looser first one.
 *
 * A row that shrinks a group of controls below the width of their own labels squeezes them even
 * when no single word breaks: that is the shape of the filter panel with five labels where one
 * was sized for one string, and of the draft notice before this fix, where the row was 146px
 * wide against 197.75px of labels at 1024. So: a flex row that is nowrap and holds two or more
 * controls must have room for those controls at their natural width.
 *
 * Deliberate horizontal scrollers and rows allowed to wrap are out of scope by construction -
 * this rule only reads nowrap rows, and it returns early for a row that has fewer than two
 * controls, because one control cannot be squeezed by a sibling.
 */
async function rowsTooNarrowForTheirControls(page: import('@playwright/test').Page) {
  return page.evaluate(() => {
    const canvas = document.createElement('canvas');
    const ctx = canvas.getContext('2d');
    const out: {controls: string[]; needed: number; available: number}[] = [];
    const scope = document.querySelector('main') || document.body;
    for (const row of Array.from(scope.querySelectorAll('*'))) {
      const cs = getComputedStyle(row);
      if (!/flex/.test(cs.display) || cs.display === 'none' || cs.flexWrap !== 'nowrap') continue;
      const controls = Array.from(row.children).filter((child) => {
        const ccs = getComputedStyle(child);
        const box = child.getBoundingClientRect();
        return (
          ccs.display !== 'none' &&
          ccs.visibility !== 'hidden' &&
          box.width > 1 &&
          (child.tagName === 'BUTTON' || child.tagName === 'A')
        );
      });
      if (controls.length < 2) continue;
      let needed = 0;
      for (const control of controls) {
        const ccs = getComputedStyle(control);
        ctx!.font = `${ccs.fontStyle} ${ccs.fontWeight} ${ccs.fontSize} ${ccs.fontFamily}`;
        const label = (control as HTMLElement).innerText.replace(/\s+/g, ' ').trim();
        needed +=
          (label ? ctx!.measureText(label).width : 0) +
          parseFloat(ccs.paddingLeft || '0') +
          parseFloat(ccs.paddingRight || '0') +
          parseFloat(ccs.borderLeftWidth || '0') +
          parseFloat(ccs.borderRightWidth || '0');
      }
      const gap = parseFloat(cs.columnGap || cs.gap || '0') || 0;
      needed += gap * (controls.length - 1);
      const available =
        row.clientWidth - parseFloat(cs.paddingLeft || '0') - parseFloat(cs.paddingRight || '0');
      if (available + 0.5 < needed) {
        out.push({
          controls: controls.map((c) => (c as HTMLElement).innerText.replace(/\s+/g, ' ').trim().slice(0, 24)),
          needed: Math.round(needed * 100) / 100,
          available: Math.round(available * 100) / 100,
        });
      }
    }
    return out;
  });
}

for (const width of WIDTHS) {
  for (const locale of LOCALES) {
    test(`${locale.name} at ${width}: no row shrinks its controls below their own labels`, async ({page}) => {
      await page.setViewportSize({width, height: 900});
      await openWithDraft(page, locale.path);
      await page
        .getByRole('button', {name: locale.name === 'en' ? /^Resume$/ : /^కొనసాగించండి$/})
        .waitFor({state: 'visible', timeout: 30000});
      expect(await rowsTooNarrowForTheirControls(page)).toEqual([]);
    });
  }
}
