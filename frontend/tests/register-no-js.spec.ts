import {test, expect} from '@playwright/test';

/**
 * A browser that does not run JavaScript is told registration needs it, and is not
 * offered a form whose submit cannot register anyone.
 *
 * The defect this pins. The register form is a real <form> with no action: its submit is
 * the page's own handler, and the photo, the consent record and the idempotency key are
 * all built in the browser. With scripting off the handler never exists, so pressing the
 * gold CTA was a native GET of /register that reloaded the page and threw away everything
 * typed. The form was still offered, which is the part that misleads.
 *
 * What the page does now: a <noscript> block in the server response hides the form and its
 * step controls and says that registration needs JavaScript, why, and how to turn it on.
 * It ships in the first response, so it needs no React, no timer and no second request.
 *
 * Both assertions matter and they are not the same one: the message must be visible with
 * scripting off, and the form must not be offered at all. A page that showed both would
 * pass a "the message is there" check while still handing over fields that cannot submit.
 */

const NEEDS_JS = /Registration needs JavaScript|నమోదుకు JavaScript అవసరం/;

test.describe('scripting off', () => {
  test.use({javaScriptEnabled: false});

  for (const path of ['/register', '/en/register']) {
    test(`${path} explains that registration needs JavaScript, and offers no form`, async ({page}) => {
      const response = await page.goto(path, {waitUntil: 'load'});
      expect(response?.status()).toBe(200);

      await expect(page.getByRole('heading', {name: NEEDS_JS})).toBeVisible();
      // How to turn it on, in the same response: a member who is told "JavaScript is
      // required" and nothing else has been told to go away.
      await expect(page.getByText(/Site settings|Safari → Advanced/)).toBeVisible();

      // The form is in the document and is not offered: hidden by the noscript style, so
      // there is no CTA to press and no native GET to fire.
      await expect(page.locator('#register-form')).toHaveCount(1);
      await expect(page.locator('#register-form')).toBeHidden();
      await expect(page.locator('.mv-register-navigation')).toBeHidden();
      // The form is still in the document, so its own submit is too; what must not exist is
      // a submit anyone can see or press.
      expect(await page.locator('#register-form button[type="submit"]:visible').count()).toBe(0);
      // Nothing claims the form is "still preparing" either - there is no form to be ready.
      await expect(page.locator('.mv-register-hint')).toBeHidden();
    });
  }
});

test.describe('scripting on', () => {
  for (const path of ['/register', '/en/register']) {
    test(`${path} shows the form, not the no-JavaScript message, and carries no duplicate id`, async ({page}) => {
      await page.goto(path, {waitUntil: 'load'});

      // The noscript copy is not rendered when the script runs.
      await expect(page.getByRole('heading', {name: NEEDS_JS})).toHaveCount(0);
      await expect(page.locator('#register-form')).toBeVisible();

      // One hint element, reached by class. It used to carry id="mv-register-not-ready"
      // on both CTAs, so getElementById answered with whichever came first.
      await expect(page.locator('.mv-register-hint')).toHaveCount(1);
      await expect(page.locator('.mv-register-hint[id]')).toHaveCount(0);

      // The whole document, not just the hint: no id is rendered twice on the page that
      // owns the registration CTA.
      const duplicates = await page.evaluate(() => {
        const seen = new Map<string, number>();
        for (const el of Array.from(document.querySelectorAll('[id]'))) {
          const id = el.getAttribute('id') || '';
          seen.set(id, (seen.get(id) || 0) + 1);
        }
        return Array.from(seen.entries()).filter(([, n]) => n > 1).map(([id, n]) => `${id} x${n}`);
      });
      expect(duplicates).toEqual([]);
    });
  }
});
