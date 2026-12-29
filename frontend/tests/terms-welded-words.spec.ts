/**
 * Two words must not be welded together by the markup.
 *
 * On /en/terms the sentence read "... a profiles + channels service</b>for Telangana ..." in the
 * served HTML: the newline between the closing tag and the next word was dropped by JSX, so the
 * text a visitor and a search engine read was "servicefor". No screenshot catches that, and no
 * copy review catches it either, because the source looks right.
 *
 * One assertion, on one sentence, and honest about its reach: a class check - "no closing inline
 * tag followed straight away by a letter" - was written and then removed, because it cannot be
 * narrowed. <span>Word</span>s (legitimate) and ...service</b>for... (the defect) are
 * markup-identical, so a regex that tries to tell them apart either misses the real defect or
 * fires on legitimate markup, and a guard that fires on legitimate markup gets an exemption and
 * then guards nothing.
 */
import { test, expect } from '@playwright/test';

test('the terms opening sentence reads as one sentence with its spaces', async ({ page }) => {
  await page.goto('/en/terms');
  const text = await page.locator('body').innerText();
  expect(text).toContain('profile and channel service for Telangana');
  expect(text, 'a plural noun phrase with a singular article').not.toContain('a profiles + channels service');
  expect(text, 'two words welded together').not.toMatch(/servicefor/i);
});
