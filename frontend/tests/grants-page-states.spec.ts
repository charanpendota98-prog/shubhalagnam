import {test, expect, type Page} from '@playwright/test';
import {localeHref} from './locale-href';
import fs from 'node:fs';

/**
 * P1-9 grants screen — visual proof of both states, in both locales, at phone and
 * desktop widths. The four grants endpoints are answered by a stateful fake so the
 * granted state and the revoked state are the page's own render of the server's
 * answer, not a hand-written mock of the DOM.
 *
 * Output: $GRANTS_SHOT_DIR (default artifacts/p1-9-grants)/grants-<locale>-<width>-<state>.png
 */
const ID = 'SYN-GRANTS-1';
const GRANTED_VIEWER = 'MV2002';
type Lang = 'te' | 'en';
const OUT = process.env.GRANTS_SHOT_DIR || 'artifacts/p1-9-grants';

async function mockGrants(page: Page) {
  let granted = true;
  const grants = () => (granted
    ? [{id: 'g1', viewer_id: GRANTED_VIEWER, field: 'birth_details',
        created_at: '2026-12-17T18:00:00+00:00', expires_at: '', revoked_at: '', active: true}]
    : []);
  const log = () => (granted
    ? [{id: 'l2', at: '2026-12-17T18:00:00+00:00', event: 'grant', viewer_id: GRANTED_VIEWER, field: 'birth_details'},
       {id: 'l1', at: '2026-12-17T18:02:00+00:00', event: 'view_allowed', viewer_id: GRANTED_VIEWER, field: 'birth_details'}]
    : [{id: 'l3', at: '2026-12-17T18:05:00+00:00', event: 'revoke', viewer_id: GRANTED_VIEWER, field: 'birth_details'},
       {id: 'l2', at: '2026-12-17T18:00:00+00:00', event: 'grant', viewer_id: GRANTED_VIEWER, field: 'birth_details'}]);
  await page.route('**/api/**', async (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path === '/api/auth/verify') return route.fulfill({json: {success: true, valid: true, tsap_id: ID}});
    if (path === `/api/profile/${ID}/grants/revoke`) {
      granted = false;
      // The store applied the revoke but the log write failed: the member must still be
      // told, in their own language, that the record of it is late.
      return route.fulfill({json: {success: true, revoked: true, grants: [], audited: false,
        warning_en: 'Access was removed. The activity log could not be written just now.',
        warning_telugu: 'యాక్సెస్ తొలగించబడింది. యాక్టివిటీ లాగ్ ఇప్పుడు రాయలేకపోయాము.'}});
    }
    if (path === `/api/profile/${ID}/grants/settings`) {
      return route.fulfill({json: {success: true, settings: {birth_details: 'per_viewer', photo: 'per_viewer'}}});
    }
    if (path === `/api/profile/${ID}/grants`) {
      return route.fulfill({json: {
        success: true,
        settings: {birth_details: 'per_viewer', photo: 'per_viewer'},
        fields: ['birth_details', 'photo'],
        modes: ['public', 'per_viewer'],
        grants: grants(),
        log: log(),
        log_note_en: 'Who you shared this with, and who opened it. We keep the most recent entries; older ones roll off.',
        log_note_telugu: 'మీరు ఎవరికి ఇచ్చారు, ఎవరు తెరిచారు.',
        audit: {audit_gaps: 0, store_status: 'ok'},
      }});
    }
    return route.fulfill({json: {success: true, items: [], profiles: [], rows: [], searches: [], saved: [], plans: [], total: 0}});
  });
}

for (const lang of ['te', 'en'] as Lang[]) {
  for (const width of [390, 1280]) {
    test(`grants page ${lang} ${width}px granted then revoked`, async ({page}) => {
      fs.mkdirSync(OUT, {recursive: true});
      const errors: string[] = [];
      page.on('pageerror', (error) => errors.push(String(error)));
      await page.setViewportSize({width, height: width === 390 ? 900 : 1100});
      await page.addInitScript(({lang, id}) => {
        localStorage.setItem('tsap_lang', lang);
        localStorage.setItem('tsap_id', id);
      }, {lang, id: ID});
      await mockGrants(page);
      await page.goto(localeHref('/me/privacy', lang));
      const panel = page.getByTestId('grants-page');
      await expect(panel).toBeVisible();

      // The capture only: anything the browser pins over the page (the fixed bottom nav,
      // the cookie notice) would sit across the middle of a tall screenshot. Hiding it
      // changes nothing the member reads on the screen itself.
      await page.evaluate(() => {
        document.querySelectorAll<HTMLElement>('body *').forEach((element) => {
          const position = getComputedStyle(element).position;
          if (position === 'fixed' || position === 'sticky') element.style.visibility = 'hidden';
        });
        // The build's own floating dev indicator is not part of the screen either.
        document.querySelectorAll<HTMLElement>('nextjs-portal').forEach((element) => {
          element.style.display = 'none';
        });
      });

      // GRANTED: the named viewer is listed with a way to take it back.
      await expect(panel.getByText(GRANTED_VIEWER).first()).toBeVisible();
      const revokeLabel = lang === 'te' ? 'తిరిగి తీసేయండి' : 'Take it back';
      const revoke = panel.getByRole('button', {name: revokeLabel, exact: true}).first();
      await expect(revoke).toBeVisible();
      const grantLabel = lang === 'te' ? 'అనుమతి ఇవ్వండి' : 'Grant access';
      await expect(panel.getByRole('button', {name: grantLabel, exact: true})).toBeVisible();
      await page.screenshot({path: `${OUT}/grants-${lang}-${width}-granted.png`, fullPage: true});
      await panel.screenshot({path: `${OUT}/panel-${lang}-${width}-granted.png`});

      // REVOKED: the same screen after taking it back, with the empty state and the row.
      await revoke.click();
      await expect(panel.getByRole('button', {name: revokeLabel, exact: true})).toHaveCount(0);
      await expect(panel.getByRole('status').first()).toContainText(lang === 'te' ? 'తీసేశారు' : 'taken back');
      // The notice is located as a live region with text, not by a sentence: a spec that
      // pins member-facing copy fails on the next vocabulary sweep, which is the shape
      // frontend/scripts/i18n-assertion-guard.test.mjs exists to catch. The empty state
      // itself is asserted above, by the grant row's controls disappearing.
      await expect(panel.getByRole('status').first()).not.toHaveText('');
      await page.screenshot({path: `${OUT}/grants-${lang}-${width}-revoked.png`, fullPage: true});
      await panel.screenshot({path: `${OUT}/panel-${lang}-${width}-revoked.png`});
      expect(errors).toEqual([]);
    });
  }
}
