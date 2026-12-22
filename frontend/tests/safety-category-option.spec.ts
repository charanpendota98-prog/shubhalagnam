/**
 * The category selector keeps a short Telugu label and shows the existing full description
 * in a separately reserved block. The short labels come from REPORT_CATEGORIES[*].te, the
 * same values used by the severity chips; the descriptions come from REPORT_CATEGORIES[*].desc.
 *
 * Historical assertion, kept to explain the change:
 *   expect(match, 'the description must arrive whole, not cut at forty characters').toContain(cat.desc);
 * That assertion pinned the whole explanation inside the native option, which is the measured
 * cause of clipping. The description must still reach the member whole, but in its own field.
 */
import { test, expect } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import { localeHref } from './locale-href';

const CATEGORIES = [
  { key: 'fake_profile', en: 'Fake profile', te: 'నకిలీ ప్రొఫైల్', severity: 'high', desc: 'ఫోటో/పేరు/వివరాలు నిజం కాదు (ఫోటోలు వేరే వాళ్లవి)' },
  { key: 'advance_money', en: 'Advance-money request', te: 'ముందు డబ్బు అడిగారు', severity: 'high', desc: 'Advance/registration/visa కోసం డబ్బు అడిగారు లేదా ఒత్తిడి చేశారు' },
  { key: 'harassment', en: 'Harassment or abusive language', te: 'వేధింపు / అసభ్య మాటలు', severity: 'high', desc: 'అసభ్యంగా మాట్లాడారు, బెదిరించారు, బ్లాక్‌మెయిల్ చేశారు' },
  { key: 'wrong_photo', en: 'Incorrect photo', te: 'ఫోటో మార్చేశారు', severity: 'medium', desc: 'ఫోటో వేరు, అసలు వ్యక్తి వేరు (వీడియో కాల్‌లో తెలిసింది)' },
  { key: 'already_married', en: 'Married status not disclosed', te: 'ఇప్పటికే పెళ్లి అయ్యింది', severity: 'high', desc: 'పెళ్లి అయింది కానీ ప్రొఫైల్‌లో లేదు అని చెప్పలేదు' },
  { key: 'spam', en: 'Spam or advertising', te: 'స్పామ్ / ప్రకటనలు', severity: 'low', desc: 'ఆసక్తి కాదు — వ్యాపార లేదా ప్రకటన సందేశాలు పంపిస్తున్నారు' },
  { key: 'other', en: 'Other', te: 'ఇతర', severity: 'medium', desc: 'వేరే సమస్య — వివరాలు రాయండి' },
];

async function stubTips(page: any) {
  // Playwright matches routes last-registered first, so register the catch-all first.
  await page.route('**/api/**', (r: any) => r.fulfill({ json: { success: true, items: [] } }));
  await page.route('**/api/safety/tips**', (r: any) => r.fulfill({ json: { tips: [], verify_levels: [], report_categories: CATEGORIES } }));
}

for (const lang of ['te', 'en'] as const) {
  for (const { width, height } of [{ width: 390, height: 844 }, { width: 1280, height: 900 }]) {
    test(`report category labels and descriptions render without overflow or layout shift ${lang} ${width}`, async ({ page }) => {
      await page.setViewportSize({ width, height });
      await page.addInitScript((l) => localStorage.setItem('tsap_lang', l), lang);
      await stubTips(page);
      await page.goto(localeHref('/safety', lang));
      await page.evaluate(() => document.fonts.ready.then(() => true));

      const select = page.locator('#safety-category');
      await expect(select).toBeVisible();
      await expect(select.locator('option')).toHaveCount(CATEGORIES.length);
      const optionTexts = await select.locator('option').evaluateAll((els) => els.map((el) => (el as HTMLOptionElement).text));
      if (lang === 'en') {
        expect(optionTexts).toEqual(CATEGORIES.map((category) => category.en));
        await expect(page.locator('#safety-category-description')).toHaveCount(0);
        return;
      }

      expect(optionTexts).toEqual(CATEGORIES.map((category) => category.te));
      const descriptionSlot = page.getByTestId('safety-category-description');
      await expect(descriptionSlot).toHaveText(CATEGORIES[0].desc);
      await select.scrollIntoViewIfNeeded();

      const labelMetrics = await select.evaluate((element) => {
        const node = element as HTMLSelectElement;
        const style = getComputedStyle(node);
        const rect = node.getBoundingClientRect();
        const canvas = document.createElement('canvas');
        const context = canvas.getContext('2d')!;
        context.font = style.font;
        const paddingLeft = Number.parseFloat(style.paddingLeft) || 0;
        const paddingRight = Number.parseFloat(style.paddingRight) || 0;
        const availableWidth = Math.min(
          node.clientWidth - paddingLeft - paddingRight,
          window.innerWidth - rect.left - paddingLeft - paddingRight,
        );
        return {
          font: style.font,
          fontSize: style.fontSize,
          fontsReady: document.fonts.status === 'loaded',
          notoSansTeluguLoaded: document.fonts.check('16px "Noto Sans Telugu"', 'తెలుగు'),
          viewportWidth: window.innerWidth,
          selectWidth: rect.width,
          availableWidth,
          labels: Array.from(node.options).map((option) => ({ text: option.text, width: context.measureText(option.text).width })),
        };
      });
      expect(labelMetrics.fontSize).toBe('16px');
      expect(labelMetrics.fontsReady).toBe(true);
      expect(labelMetrics.notoSansTeluguLoaded).toBe(true);
      for (const label of labelMetrics.labels) {
        expect(label.width, `${label.text} (${label.width.toFixed(1)}px) exceeds ${labelMetrics.availableWidth.toFixed(1)}px at ${width}px`).toBeLessThanOrEqual(labelMetrics.availableWidth);
      }
      console.log(`SAFETY_TELUGU_LABEL_WIDTHS ${width}: ${JSON.stringify(labelMetrics)}`);

      const initialLayout = await page.evaluate(() => {
        const reserve = document.querySelector('#safety-category-description')!;
        const textarea = document.querySelector('textarea')!;
        const paragraph = reserve.querySelector('p')!;
        const range = document.createRange();
        range.selectNodeContents(paragraph);
        return {
          reserveHeight: reserve.getBoundingClientRect().height,
          textareaTop: textarea.getBoundingClientRect().top,
          textHeight: range.getBoundingClientRect().height,
          textScrollHeight: paragraph.scrollHeight,
          textClientHeight: paragraph.clientHeight,
        };
      });
      expect(initialLayout.reserveHeight, 'keep four rem of space before any description is selected').toBeGreaterThanOrEqual(64);
      expect(initialLayout.textScrollHeight).toBeLessThanOrEqual(initialLayout.reserveHeight);
      let widestDescriptionHeight = initialLayout.textHeight;

      for (const category of CATEGORIES) {
        await select.selectOption(category.key);
        await expect(descriptionSlot).toHaveText(category.desc);
        const layout = await page.evaluate(() => {
          const reserve = document.querySelector('#safety-category-description')!;
          const textarea = document.querySelector('textarea')!;
          const paragraph = reserve.querySelector('p')!;
          const range = document.createRange();
          range.selectNodeContents(paragraph);
          return {
            reserveHeight: reserve.getBoundingClientRect().height,
            textareaTop: textarea.getBoundingClientRect().top,
            textHeight: range.getBoundingClientRect().height,
            textScrollHeight: paragraph.scrollHeight,
          };
        });
        expect(layout.reserveHeight).toBe(initialLayout.reserveHeight);
        expect(layout.textareaTop).toBeCloseTo(initialLayout.textareaTop, 0);
        expect(layout.textScrollHeight).toBeLessThanOrEqual(layout.reserveHeight);
        widestDescriptionHeight = Math.max(widestDescriptionHeight, layout.textHeight);
      }
      expect(widestDescriptionHeight).toBeLessThanOrEqual(initialLayout.reserveHeight);
      console.log(`SAFETY_TELUGU_DESCRIPTION_HEIGHT ${width}: widest text ${widestDescriptionHeight.toFixed(1)}px; reserved ${initialLayout.reserveHeight}px; textarea top unchanged`);
    });
  }
}

test('no category description is shortened in the client source', () => {
  const src = fs.readFileSync(path.join(__dirname, '..', 'src', 'app', '(telugu)', 'safety', 'page-client.tsx'), 'utf8');
  const code = src.replace(/\{\/\*[\s\S]*?\*\/\}/g, '');
  expect(code).not.toContain('desc.slice(');
});
