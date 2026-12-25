import {localeHref} from "./locale-href";
import {test,expect} from '@playwright/test';
import fs from 'node:fs';

/**
 * A member's own words are not an API message.
 *
 * The biodata document used to render every field through apiDisplayMessage(), the
 * sanitizer for server responses. That helper decides what a *message* may say, so a
 * value it does not recognise as prose is replaced by the caller's note - first Telugu
 * script, then transliterated Telugu, and after the 429 patch anything shaped like a
 * machine code. `Sai_Krishna` is a community a member could type and `M_SC_physics` is
 * a gothram; both were silently replaced by "Not available in English" on the card, in
 * the WhatsApp text and in the JPG the member was about to send.
 *
 * What that half still does on main after #840, measured rather than assumed: #840 took
 * the explicit _en fields out of the machine-code filter at 02:58Z, so a value shaped
 * like Sai_Krishna or M_SC_physics prints unchanged again and the machine-code test below
 * passes on main without this change. The loss that remains is the OTHER heuristic - a
 * value matching ROMAN_TELUGU, the transliterated-Telugu word list in api.ts whose words
 * include garu. That is the case this change actually fixes, so it has its own test.
 *
 * These two tests pin the page's own rule instead: print the member's text as written,
 * and use the note only where the English document genuinely cannot set the value,
 * which is a value written in Telugu script. The canvas, the WhatsApp text and the JPG
 * all read the same field helper, so each is asserted rather than assumed.
 */

const COMMUNITY = 'Sai_Krishna';
const GOTHRAM = 'M_SC_physics';
const TELUGU_GOTHRAM = 'కాశ్యప';
// Roman-Telugu, not Telugu script: garu is in api.ts's ROMAN_TELUGU word list.
const ROMAN_TELUGU_NAME = 'Ramesh garu';

async function openHinduForm(page: import('@playwright/test').Page, lang: 'en' | 'te') {
  const te = lang === 'te';
  await page.setViewportSize({width: 390, height: 1000});
  await page.addInitScript(l => {
    localStorage.setItem('tsap_lang', l);
    (window as any).__shares = [];
    window.open = (url) => {(window as any).__shares.push(String(url)); return null;};
  }, lang);
  await page.route('**/api/**', route => {
    if (route.request().method() !== 'GET') return route.abort();
    return route.fulfill({json: {success: true, items: []}});
  });
  await page.goto(localeHref('/biodata', lang));
  await page.locator('#biodata-religion').selectOption('Hindu');
  await page.getByRole('button', {name: te ? 'వివరాలను ఎడిట్ చేయండి' : 'Edit details', exact: true}).click();
}

test('biodata English document prints member text that looks like a machine code', async ({page}, info) => {
  let writes = 0;
  page.on('request', request => { if (request.url().includes('/api/') && request.method() !== 'GET') writes++; });
  await openHinduForm(page, 'en');
  await page.getByLabel('Community', {exact: true}).fill(COMMUNITY);
  await page.getByLabel('Gothram', {exact: true}).fill(GOTHRAM);
  await page.getByRole('button', {name: 'Preview', exact: true}).click();

  const canvas = page.locator('#biodata-canvas');
  const text = await canvas.innerText();
  expect(text).toContain(COMMUNITY);
  expect(text).toContain(GOTHRAM);
  expect(text).not.toContain('Not available in English');
  await canvas.screenshot({path: info.outputPath('canvas.png')});

  // The WhatsApp text is built by the same field helper.
  await page.getByRole('button', {name: 'Share on WhatsApp', exact: true}).click();
  const shared = await page.evaluate(() => new URL((window as any).__shares.at(-1)).searchParams.get('text') || '');
  expect(shared).toContain(COMMUNITY);
  expect(shared).toContain(GOTHRAM);
  expect(shared).not.toContain('Not available in English');

  // The JPG is a capture of the same canvas element, so the values above are what it
  // renders. Prove the export path actually runs and produces the full-size document.
  const [download] = await Promise.all([
    page.waitForEvent('download'),
    page.getByRole('button', {name: 'Download HD JPG', exact: true}).click(),
  ]);
  await download.saveAs(info.outputPath('export.jpg'));
  const src = 'data:image/jpeg;base64,' + fs.readFileSync(info.outputPath('export.jpg')).toString('base64');
  const size = await page.evaluate(async image => {
    const probe = new Image();
    probe.src = image;
    await probe.decode();
    return {width: probe.width, height: probe.height};
  }, src);
  expect(size.width).toBe(2000);
  expect(size.height).toBeGreaterThan(1800);

  expect(writes).toBe(0);
});

test('biodata English document prints a Roman-Telugu member value', async ({page}, info) => {
  await openHinduForm(page, 'en');
  await page.getByLabel('Full name', {exact: true}).fill(ROMAN_TELUGU_NAME);
  await page.getByRole('button', {name: 'Preview', exact: true}).click();

  const canvas = page.locator('#biodata-canvas');
  const text = await canvas.innerText();
  // Red on main: the field helper called apiDisplayMessage, which rejects anything
  // matching ROMAN_TELUGU and returns the caller's note. Green here because the page
  // prints the member's own text and only Telugu script falls back.
  expect(text).toContain(ROMAN_TELUGU_NAME);
  expect(text).not.toContain('Not available in English');
  await canvas.screenshot({path: info.outputPath('canvas-roman-telugu.png')});
});

test('biodata English document says so only when the value is in Telugu script', async ({page}) => {
  await openHinduForm(page, 'en');
  await page.getByLabel('Gothram', {exact: true}).fill(TELUGU_GOTHRAM);
  await page.getByRole('button', {name: 'Preview', exact: true}).click();
  const english = await page.locator('#biodata-canvas').innerText();
  expect(english).toContain('Not available in English');
  expect(english).not.toContain(TELUGU_GOTHRAM);
});

test('biodata Telugu document prints the same value as written', async ({page}) => {
  await openHinduForm(page, 'te');
  await page.getByLabel('గోత్రం', {exact: true}).fill(TELUGU_GOTHRAM);
  await page.getByRole('button', {name: 'ప్రివ్యూ చూపించండి', exact: true}).click();
  const telugu = await page.locator('#biodata-canvas').innerText();
  expect(telugu).toContain(TELUGU_GOTHRAM);
  expect(telugu).not.toContain('Not available in English');
});
