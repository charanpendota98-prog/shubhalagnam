/**
 * Each regional hub card must carry a Telugu sentence, with the hub's districts on their own line.
 *
 * The card used to hold one line of English place names under a Telugu title: a fragment that
 * repeated the pills in the wrong language and said nothing about the families the hub covers.
 * The card now carries a sentence, and the districts keep their own line under it, derived from
 * the same district data the pills read so one district cannot appear in two spellings.
 *
 * English product words (IT, MNC) are not the defect and this spec does not forbid them.
 */
import { test, expect } from '@playwright/test';
import { localeHref } from './locale-href';

const TELUGU = /[\u0C00-\u0C7F]/;
const LATIN = /[A-Za-z]/;

test('every regional card has a Telugu sentence and its districts on their own line', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 1000 });
  await page.goto(localeHref('/districts', 'te'));

  const cards = await page.evaluate(() => {
    return [...document.querySelectorAll('div.rounded-3xl')]
      .map((card) => ({
        title: (card.querySelector('h3')?.textContent || '').trim(),
        paras: [...card.querySelectorAll('p')].map((p) => (p.textContent || '').trim()),
        pills: [...card.querySelectorAll('a[href*="/matches?district="]')]
          .filter((a) => !(a.textContent || '').includes('→'))
          .map((a) => (a.textContent || '').trim()),
      }))
      .filter((c) => c.title && c.pills.length > 0);
  });

  expect(cards.length, 'the five regional hub cards must render').toBeGreaterThanOrEqual(5);

  for (const card of cards) {
    const sentence = card.paras[0] || '';
    expect(sentence, `${card.title}: the card must carry a Telugu sentence`).toMatch(TELUGU);
    expect(sentence, `${card.title}: the sentence must end as a sentence: ${sentence}`).toMatch(/[.।]$/);
    expect(sentence.split(/\s+/).filter(Boolean).length, `${card.title}: "${sentence}" is too short to be a sentence`).toBeGreaterThanOrEqual(5);

    const list = card.paras[1] || '';
    expect(list, `${card.title}: the districts must keep their own line`).toMatch(TELUGU);
    for (const pill of card.pills) {
      expect(list, `${card.title}: pill "${pill}" is missing from the district line "${list}"`).toContain(pill);
    }
    // A place name in Latin script is not a defect (the NRI hub names its countries in both
    // scripts); what must not happen is a piece of the line with no Telugu in it at all.
    for (const piece of list.split(/[,&]/).map((x) => x.trim()).filter(Boolean)) {
      expect(piece, `${card.title}: "${piece}" is a piece of the district line with no Telugu`).toMatch(TELUGU);
    }
    // One conjunction for the whole site: the last district is joined with " & ", never a
    // trailing comma, never "and", never two ampersands. A separator drifts one card at a time.
    expect(list.match(/ & /g)?.length ?? 0, `${card.title}: the district line must use " & " once: ${list}`).toBe(1);
    expect(list, `${card.title}: the district line ends with a separator: ${list}`).not.toMatch(/[,&]\s*$/);
    expect(list, `${card.title}: the district line uses "and" instead of " & ": ${list}`).not.toMatch(/\band\b/);
  }
});

test('the section heading carries no English gloss', async ({ page }) => {
  await page.goto(localeHref('/districts', 'te'));
  const heading = await page.locator('h2:has-text("ప్రముఖ ప్రాంతీయ")').first().innerText();
  expect(heading.trim()).toBe('ప్రముఖ ప్రాంతీయ వివాహ విభాగాలు');
  expect(LATIN.test(heading), `the Telugu heading carries Latin letters: ${heading}`).toBe(false);
});
