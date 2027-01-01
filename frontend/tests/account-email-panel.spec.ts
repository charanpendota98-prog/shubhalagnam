import {test, expect, type Page} from './fixtures/api-stub-guard';
import {localeHref} from './locale-href';

/**
 * Phone-only members add and verify an email from /me > Privacy & Export. The panel must
 * never claim verification the server did not confirm, must not send a request on invalid
 * input, and must never show a write form while the profile read is failing.
 */
const ID = 'SYN-EMAIL-PANEL';
type Mode = {email: string; verified: boolean; readFail: boolean};
type Seen = {path: string; body: any}[];

async function open(page: Page, mode: Mode, seen: Seen, over: Record<string, (body: any) => {status: number; json: any}> = {}, width = 390) {
  await page.setViewportSize({width, height: 900});
  await page.addInitScript((id) => { localStorage.setItem('tsap_lang', 'en'); localStorage.setItem('tsap_id', id); }, ID);
  await page.route('**/api/**', async (r) => {
    const req = r.request();
    const p = new URL(req.url()).pathname;
    if (p === '/api/auth/verify') return r.fulfill({json: {valid: true, tsap_id: ID}});
    if (p === `/api/profile/${ID}`) {
      if (mode.readFail) return r.fulfill({status: 503, json: {detail: 'Synthetic read failure'}});
      return r.fulfill({json: {success: true, profile: {tsap_id: ID, email: mode.email, email_verified: mode.verified}, completeness_score: 10, missing_fields: []}});
    }
    if (req.method() === 'POST' && p.startsWith('/api/auth/')) {
      const body = req.postDataJSON();
      seen.push({path: p, body});
      if (over[p]) { const o = over[p](body); if (o.status === 0) return r.abort('failed'); await new Promise((x) => setTimeout(x, o.json?.delay_ms || 0)); return r.fulfill({status: o.status, json: o.json}); }
      return r.fulfill({json: {success: true}});
    }
    return r.fulfill({json: {success: true, items: [], entries: [], receipts: []}});
  });
  await page.goto(localeHref('/me', 'en'));
  await page.locator('.account-secondary-nav summary').click();
  await page.getByRole('button', {name: 'Privacy & Export', exact: true}).click();
  return page.getByRole('region', {name: 'Email and account recovery'});
}

test('phone-only member adds an email, verifies it, and nothing is claimed early', async ({page}) => {
  const seen: Seen = [];
  const panel = await open(page, {email: '', verified: false, readFail: false}, seen, {
    '/api/auth/add-email': (b) => b.password === 'right-pass' ? {status: 200, json: {success: true, sent: true}} : {status: 401, json: {detail: '❌ Password సరిగా లేదు'}},
    '/api/auth/verify-email': (b) => b.code === '12345678' ? {status: 200, json: {success: true, email_verified: true}} : {status: 400, json: {detail: 'Invalid code'}},
  });
  await expect(panel.getByLabel('Email address')).toBeVisible();
  // invalid input: no request
  await panel.getByLabel('Email address').fill('not-an-email');
  await panel.getByLabel('Password (to confirm)').fill('right-pass');
  await panel.getByRole('button', {name: 'Send code'}).click();
  await expect(panel.getByRole('alert')).toHaveText('Enter a valid email address.');
  expect(seen.length).toBe(0);
  // wrong password: stays on the add form, password cleared
  await panel.getByLabel('Email address').fill('Member@Example.com');
  await panel.getByLabel('Password (to confirm)').fill('wrong');
  await panel.getByRole('button', {name: 'Send code'}).click();
  await expect(panel.getByRole('alert')).toHaveText('That password is incorrect. Try again.');
  await expect(panel.getByLabel('8-digit code')).toHaveCount(0);
  await expect(panel.getByLabel('Password (to confirm)')).toHaveValue('');
  expect(seen[0]).toEqual({path: '/api/auth/add-email', body: {tsap_id: ID, password: 'wrong', email: 'member@example.com'}});
  // success -> code stage, still "not verified yet"
  await panel.getByLabel('Password (to confirm)').fill('right-pass');
  await panel.getByRole('button', {name: 'Send code'}).click();
  await expect(panel.getByText('Email not verified yet:')).toBeVisible();
  await expect(panel.getByText('Verified email:')).toHaveCount(0);
  // bad code
  await panel.getByLabel('8-digit code').fill('1234');
  await panel.getByRole('button', {name: 'Verify email'}).click();
  await expect(panel.getByRole('alert')).toHaveText('Enter the 8-digit code.');
  await panel.getByLabel('8-digit code').fill('00000000');
  await panel.getByRole('button', {name: 'Verify email'}).click();
  await expect(panel.getByText('Verified email:')).toHaveCount(0);
  await expect(panel.getByRole('alert')).toBeVisible();
  // good code
  await panel.getByLabel('8-digit code').fill('12345678');
  await panel.getByRole('button', {name: 'Verify email'}).click();
  await expect(panel.getByText('Verified email:')).toBeVisible();
  await expect(panel.getByLabel('8-digit code')).toHaveCount(0);
  expect(seen.filter((s) => s.path === '/api/auth/verify-email').pop()?.body).toEqual({tsap_id: ID, code: '12345678'});
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true);
});

test('a 200 that does not confirm verification is not shown as verified', async ({page}) => {
  const seen: Seen = [];
  const panel = await open(page, {email: 'a@b.co', verified: false, readFail: false}, seen, {'/api/auth/verify-email': () => ({status: 200, json: {success: true}})});
  await panel.getByLabel('8-digit code').fill('12345678');
  await panel.getByRole('button', {name: 'Verify email'}).click();
  await expect(panel.getByRole('alert')).toContainText('could not be confirmed');
  await expect(panel.getByText('Verified email:')).toHaveCount(0);
});

test('unverified email can resend a code only with the password', async ({page}) => {
  const seen: Seen = [];
  const panel = await open(page, {email: 'a@b.co', verified: false, readFail: false}, seen, {'/api/auth/send-verify-email': () => ({status: 200, json: {success: true, sent: true}})});
  await panel.getByRole('button', {name: 'Resend code'}).click();
  await expect(panel.getByRole('alert')).toHaveText('Enter your password to resend the code.');
  expect(seen.length).toBe(0);
  await panel.getByLabel('Need a new code? Password').fill('pw');
  await panel.getByRole('button', {name: 'Resend code'}).click();
  await expect(panel.getByRole('status').filter({hasText: 'new code'})).toBeVisible();
  expect(seen[0]).toEqual({path: '/api/auth/send-verify-email', body: {tsap_id: ID, password: 'pw'}});
});

test('verified email shows no write form', async ({page}) => {
  const panel = await open(page, {email: 'ok@b.co', verified: true, readFail: false}, []);
  await expect(panel.getByText('Verified email:')).toBeVisible();
  await expect(panel.locator('input')).toHaveCount(0);
});

test('profile read failure shows retry and no write form, retry recovers', async ({page}) => {
  const mode: Mode = {email: '', verified: false, readFail: true};
  const panel = await open(page, mode, []);
  await expect(panel.getByRole('alert')).toContainText('could not be loaded');
  await expect(panel.locator('input')).toHaveCount(0);
  mode.readFail = false;
  await panel.getByRole('button', {name: 'Retry email details'}).click();
  await expect(panel.getByLabel('Email address')).toBeVisible();
});

test('lost add-email response: panel re-reads the account and moves to the code stage', async ({page}) => {
  const seen: Seen = [];
  const mode: Mode = {email: '', verified: false, readFail: false};
  const panel = await open(page, mode, seen, {'/api/auth/add-email': () => { mode.email = 'lost@b.co'; return {status: 0, json: {}}; }});
  await panel.getByLabel('Email address').fill('lost@b.co');
  await panel.getByLabel('Password (to confirm)').fill('pw');
  await panel.getByRole('button', {name: 'Send code'}).click();
  await expect(panel.getByText('Email not verified yet:')).toBeVisible();
  await expect(panel.getByLabel('8-digit code')).toBeVisible();
  await expect(panel.getByLabel('Email address')).toHaveCount(0);
});

test('409 on add-email (account already has an email) re-reads instead of leaving a stale form', async ({page}) => {
  const mode: Mode = {email: '', verified: false, readFail: false};
  const panel = await open(page, mode, [], {'/api/auth/add-email': () => { mode.email = 'x@b.co'; return {status: 409, json: {detail: 'Already has email'}}; }});
  await panel.getByLabel('Email address').fill('x@b.co');
  await panel.getByLabel('Password (to confirm)').fill('pw');
  await panel.getByRole('button', {name: 'Send code'}).click();
  await expect(panel.getByLabel('8-digit code')).toBeVisible();
});

test('double click sends one add-email request', async ({page}) => {
  const seen: Seen = [];
  const panel = await open(page, {email: '', verified: false, readFail: false}, seen, {'/api/auth/add-email': () => ({status: 200, json: {success: true, sent: true, delay_ms: 600}})});
  await panel.getByLabel('Email address').fill('d@b.co');
  await panel.getByLabel('Password (to confirm)').fill('pw');
  await panel.getByRole('button', {name: 'Send code'}).dblclick();
  await expect(panel.getByLabel('8-digit code')).toBeVisible();
  expect(seen.filter((x) => x.path === '/api/auth/add-email').length).toBe(1);
});

test('client email check matches the server pattern (one-letter TLD rejected, no request)', async ({page}) => {
  const seen: Seen = [];
  const panel = await open(page, {email: '', verified: false, readFail: false}, seen);
  await panel.getByLabel('Email address').fill('a@b.c');
  await panel.getByLabel('Password (to confirm)').fill('pw');
  await panel.getByRole('button', {name: 'Send code'}).click();
  await expect(panel.getByRole('alert')).toHaveText('Enter a valid email address.');
  expect(seen.length).toBe(0);
});

for (const [name, mode] of [['no email', {email: '', verified: false, readFail: false}], ['unverified', {email: 'a@b.co', verified: false, readFail: false}], ['verified', {email: 'a@b.co', verified: true, readFail: false}], ['read error', {email: '', verified: false, readFail: true}]] as [string, Mode][]) {
  test(`320px layout does not overflow: ${name}`, async ({page}) => {
    const panel = await open(page, mode, [], {}, 320);
    await expect(panel.locator('h2')).toBeVisible();
    await expect(panel.getByRole('status').filter({hasText: 'Loading'})).toHaveCount(0);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true);
  });
}
