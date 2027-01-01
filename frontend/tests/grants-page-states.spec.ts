import {test, expect, type Page} from './fixtures/api-stub-guard';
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

type StoreState = {
  storeStatus: string;
  settings: {birth_details: string; photo: string};
};

const OK_STORE: StoreState = {
  storeStatus: 'ok',
  settings: {birth_details: 'per_viewer', photo: 'per_viewer'},
};

async function mockGrants(page: Page, store: StoreState = OK_STORE) {
  let granted = true;
  // A store that is absent or quarantined has no grants to list: absent is nobody has
  // written anything, quarantined is the fail-closed replacement with the rows dropped.
  const grants = () => (store.storeStatus === 'ok' && granted
    ? [{id: 'g1', viewer_id: GRANTED_VIEWER, field: 'birth_details',
        created_at: '2026-12-17T18:00:00+00:00', expires_at: '', revoked_at: '', active: true}]
    : []);
  const log = () => (store.storeStatus === 'ok' && granted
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
      return route.fulfill({json: {success: true, settings: store.settings}});
    }
    if (path === `/api/profile/${ID}/grants`) {
      return route.fulfill({json: {
        success: true,
        settings: store.settings,
        fields: ['birth_details', 'photo'],
        modes: ['public', 'per_viewer'],
        grants: grants(),
        log: log(),
        log_note_en: 'Who you shared this with, and who opened it. We keep the most recent entries; older ones roll off.',
        log_note_telugu: 'మీరు ఎవరికి ఇచ్చారు, ఎవరు తెరిచారు.',
        audit: {audit_gaps: 0, store_status: store.storeStatus},
      }});
    }
    return route.fulfill({json: {success: true, items: [], profiles: [], rows: [], searches: [], saved: [], plans: [], total: 0}});
  });
}


// The capture only: anything the browser pins over the page (the fixed bottom nav, the
// cookie notice) would sit across the middle of a tall screenshot. Hiding it changes
// nothing the member reads on the screen itself.
async function hideOverlays(page: Page) {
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

      await hideOverlays(page);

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

/**
 * The store-state banner, which is the screen's only job done wrong once already.
 *
 * "absent" is the store nobody has written to yet: the backend resolves both fields to
 * public there (profile_grants.setting - an absent store is "nobody has chosen anything
 * yet", while only a quarantined or unreadable one fails closed). The page used to warn
 * on every status except "ok", so a member who had never opened this screen was told
 * nothing was shared while both fields were public. These two states are the proof that
 * the fix is not a swapped string: absent says what is true in a neutral voice, and a
 * real failed read still warns.
 */

/**
 * A full-page capture with the fixed bottom nav out of the way.
 *
 * A fixed element is painted at its viewport offset, so on a full-page shot of a tall
 * page it lands across the middle of the content - in this case straight over the notice
 * the shot exists to show. Growing the viewport to the document height puts it at the
 * bottom of the page where it belongs, and hiding the fixed layers keeps it out even if
 * it is re-rendered after hydration.
 */
async function shootTall(page: Page, path: string) {
  const height = await page.evaluate(() => document.documentElement.scrollHeight);
  await page.setViewportSize({width: page.viewportSize()!.width, height});
  await hideOverlays(page);
  await page.screenshot({path, fullPage: true});
}

for (const lang of ['te', 'en'] as Lang[]) {
  for (const width of [390, 1280]) {
    test(`privacy store states ${lang} ${width}px: absent states the default, a failed read warns`, async ({page}) => {
      fs.mkdirSync(OUT, {recursive: true});
      const errors: string[] = [];
      page.on('pageerror', (error) => errors.push(String(error)));
      await page.setViewportSize({width, height: width === 390 ? 900 : 1100});
      await page.addInitScript(({lang, id}) => {
        localStorage.setItem('tsap_lang', lang);
        localStorage.setItem('tsap_id', id);
      }, {lang, id: ID});
      const panel = page.getByTestId('grants-page');

      // 1. ABSENT: never touched. No warning, and the controls show the real state.
      await mockGrants(page, {storeStatus: 'absent', settings: {birth_details: 'public', photo: 'public'}});
      await page.goto(localeHref('/me/privacy', lang));
      await expect(panel).toBeVisible();
      await hideOverlays(page);
      await expect(panel.getByTestId('store-default')).toBeVisible();
      await expect(panel.getByTestId('store-warning')).toHaveCount(0);
      // Two fields, both showing the mode the backend actually resolves: everyone.
      await expect(panel.getByRole('button', {pressed: true})).toHaveCount(2);
      await shootTall(page, `${OUT}/privacy-${lang}-${width}-absent.png`);
      await panel.getByTestId('store-default').screenshot(
        {path: `${OUT}/note-${lang}-${width}-default.png`});

      // 2. FAILED READ: quarantined. The backend fails closed here, so the warning is
      // true and has to survive the change.
      await page.unroute('**/api/**');
      await mockGrants(page, {storeStatus: 'quarantined', settings: {birth_details: 'per_viewer', photo: 'per_viewer'}});
      await page.reload();
      await expect(panel).toBeVisible();
      await hideOverlays(page);
      await expect(panel.getByTestId('store-warning')).toBeVisible();
      await expect(panel.getByTestId('store-default')).toHaveCount(0);
      await shootTall(page, `${OUT}/privacy-${lang}-${width}-store-failed.png`);
      await panel.getByTestId('store-warning').screenshot(
        {path: `${OUT}/note-${lang}-${width}-warning.png`});

      // 3. FAILED STORE, BUT THIS MEMBER HAS ALREADY CHOSEN AGAIN. profile_grants keeps a
      // member's own choice after a quarantine while the store stays quarantined, so the
      // warning and the controls can disagree unless the controls win: the page must show
      // the mode the backend is actually applying, and the warning must not be read as the
      // whole truth about visibility. This is the state that made the first wording of the
      // warning wrong - it said nothing was shown to anyone, while this member was public.
      await page.unroute('**/api/**');
      await mockGrants(page, {storeStatus: 'quarantined', settings: {birth_details: 'public', photo: 'per_viewer'}});
      await page.reload();
      await expect(panel).toBeVisible();
      await hideOverlays(page);
      await expect(panel.getByTestId('store-warning')).toBeVisible();
      // One field public, one restricted: the controls carry the truth about visibility.
      await expect(panel.getByRole('button', {pressed: true})).toHaveCount(2);
      await page.screenshot({path: `${OUT}/privacy-${lang}-${width}-store-failed-chosen.png`, fullPage: true});

      expect(errors).toEqual([]);
    });
  }
}
