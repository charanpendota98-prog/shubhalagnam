/**
 * A report category's description must reach the member whole.
 *
 * The defect: the Telugu option rendered `${c.te} — ${c.desc.slice(0, 40)}`, so every category
 * description was cut mid-word at forty characters - in the option list, in the selected
 * value, and in anything that reads the control aloud. The English option carried no
 * description at all. Raising the number would have been the same defect with a bigger
 * number, so the slice is gone and the whole sentence is in the option.
 *
 * The fixture's description is longer than forty characters on purpose: a short one would
 * pass either way and prove nothing.
 */
import { test, expect } from './fixtures/api-stub-guard';
import fs from 'node:fs';
import path from 'node:path';
import { localeHref } from './locale-href';

const DESC = 'ఫోటో/పేరు/వివరాలు నిజం కాదు (ఫోటోలు వేరే వాళ్లవి) — ఈ వాక్యం నలభై అక్షరాల కంటే పొడవుగా ఉంది, కాబట్టి కత్తిరింపు ఉంటే ఇక్కడ కనిపిస్తుంది';
const CATEGORIES = [
  { key: 'fake_profile', en: 'Fake profile', te: 'నకిలీ ప్రొఫైల్', severity: 'high', desc: DESC },
  { key: 'other', en: 'Other', te: 'ఇతర', severity: 'medium', desc: 'వేరే సమస్య — వివరాలు రాయండి' },
];

async function stubTips(page: any) {
  // Playwright matches routes last-registered first, so the catch-all goes down before the
  // specific one, or it swallows the payload the page needs.
  await page.route('**/api/**', (r: any) => r.fulfill({ json: { success: true, items: [] } }));
  await page.route('**/api/safety/tips**', (r: any) => r.fulfill({ json: { tips: [], verify_levels: [], report_categories: CATEGORIES } }));
}

for (const lang of ['te', 'en'] as const) {
  for (const width of [390, 1280]) {
    test(`report category descriptions are complete ${lang} ${width}`, async ({ page }) => {
      await page.setViewportSize({ width, height: 1000 });
      await page.addInitScript((l) => localStorage.setItem('tsap_lang', l), lang);
      await stubTips(page);
      await page.goto(localeHref('/safety', lang));
      const select = page.locator('#safety-category');
      await expect(select).toBeVisible();
      await expect(select.locator('option')).toHaveCount(CATEGORIES.length);
      const texts = await select.locator('option').evaluateAll((els) => els.map((el) => (el as HTMLOptionElement).text));
      if (lang === 'te') {
        for (const cat of CATEGORIES) {
          const match = texts.find((t) => t.includes(cat.te));
          expect(match, `no option for ${cat.key} in ${JSON.stringify(texts)}`).toBeTruthy();
          expect(match, 'the description must arrive whole, not cut at forty characters').toContain(cat.desc);
        }
      } else {
        expect(texts).toEqual(CATEGORIES.map((c) => c.en));
      }
    });
  }
}

test('no category description is shortened by a slice in the source', () => {
  const src = fs.readFileSync(path.join(__dirname, '..', 'src', 'app', '(telugu)', 'safety', 'page-client.tsx'), 'utf8');
  const code = src.replace(/\{\/\*[\s\S]*?\*\/\}/g, '');
  expect(code).not.toContain('desc.slice(');
});
