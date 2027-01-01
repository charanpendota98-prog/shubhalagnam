import {localeHref} from "./locale-href";
import {test,expect} from './fixtures/api-stub-guard';
for(const lang of ['en','te'])for(const width of [320,390,1280])test(`referral entry validates failures, retries and exact bonus ${lang} ${width}`,async({page})=>{
 await page.setViewportSize({width,height:950});await page.addInitScript(l=>localStorage.setItem('tsap_lang',l),lang);
 let data:any={success:false,valid_code:true,referrer_name:'Fictional Referrer',bonus_credits:1};let calls=0;const errors:string[]=[];page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/api/**',r=>{if(r.request().url().includes('/api/referral/click/')){calls++;return r.fulfill({json:data})}return r.fulfill({json:{success:true}})});
 await page.goto(localeHref('/r/TESTCODE',lang));const alert=page.locator('.mv-partner-workspace [role=alert]');await expect(alert).toBeVisible();await page.waitForTimeout(1700);await expect(page).toHaveURL(/\/r\/TESTCODE$/);expect(await page.evaluate(()=>localStorage.getItem('tsap_ref_from_link'))).toBeNull();const initialCalls=calls;expect([1,2]).toContain(initialCalls);
 for(const bad of [{success:true,valid_code:true,referrer_name:{name:'Fictional'},bonus_credits:1},{success:true,valid_code:true,referrer_name:'Fictional',bonus_credits:-1},{success:true,valid_code:true,referrer_name:'Fictional',bonus_credits:'1'},{success:true,valid_code:true,referrer_name:'Fictional',bonus_credits:1.5}]){data=bad;const before=calls;await alert.getByRole('button').click();await expect.poll(()=>calls).toBe(before+1);await expect(alert).toBeVisible();await expect(page.locator('.mv-partner-workspace:visible')).not.toContainText('[object Object]')}
 await page.screenshot({path:`artifacts/referral-landing/error-${lang}-${width}.png`});data={success:true,valid_code:false};await alert.getByRole('button').click();await expect(page.locator('h1')).toContainText(lang==='en'?'not found':'దొరకలేదు');
 expect(calls-initialCalls).toBe(5);const beforeReload=calls;data={success:true,valid_code:true,referrer_name:'Fictional Referrer',bonus_credits:0};await page.goto(localeHref('/r/TESTCODE',lang));await expect(page.locator('.mv-partner-workspace:visible')).toHaveCount(1);await expect(page.locator('.mv-partner-workspace:visible')).toContainText(lang==='te'?'0 అదనపు పరిచయాలు ఉచితం':'+0 credits');await expect(page.locator('.mv-partner-workspace:visible')).not.toContainText('+1');await page.screenshot({path:`artifacts/referral-landing/zero-${lang}-${width}.png`});expect(await page.evaluate(()=>localStorage.getItem('tsap_ref_from_link'))).toBe('TESTCODE');expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBe(true);await expect(page).toHaveURL(/\/register\?ref=TESTCODE$/, {timeout:8000});expect(errors).toEqual([]);expect([1,2]).toContain(calls-beforeReload);
});

for(const bonus of [1,2])test(`positive referral bonus ${bonus} preserves invite and campaign`,async({page})=>{
 const campaign='A'.repeat(24);let search='';await page.addInitScript(()=>localStorage.setItem('tsap_lang','en'));await page.route('**/api/**',r=>{const u=new URL(r.request().url());if(u.pathname.includes('/api/referral/click/')){search=u.search;return r.fulfill({json:{success:true,valid_code:true,referrer_name:'Fictional Referrer',bonus_credits:bonus}})}return r.fulfill({json:{success:true}})});await page.goto(localeHref(`/r/TESTCODE?inv=INVITE01&campaign=${campaign}`,"en"));await expect(page.locator('.mv-partner-workspace:visible')).toContainText(`+${bonus} credit`);await expect(page.locator('.mv-partner-workspace:visible')).toContainText(`${bonus} bonus ${bonus===1?'credit':'credits'} from your friend`);await expect(page).toHaveURL(localeHref(`/register?ref=TESTCODE&inv=INVITE01&campaign=${campaign}`,"en"),{timeout:8000});expect(search).toContain('inv=INVITE01');expect(search).toContain(`campaign=${campaign}`);
});

/* The retry path, asserted on its own.
 *
 * A guard against a double-counted referral click reads a storage key before posting.
 * If that guard is scoped to a click rather than to a document, the retry button stops
 * re-calling - the member is stranded on an error they cannot clear, on a page they
 * reached from a link somebody sent them. That is what happened once, and the only thing
 * that caught it was this file's other tests. This one exists so the next person who
 * touches the storage key cannot break the retry silently: a failed click must be
 * retryable, and a retry must actually post. */
for (const lang of ['en', 'te'] as const) test(`referral retry re-posts after a failed click ${lang}`, async ({page}) => {
  let calls = 0;
  /* First response is a FAILURE, so the page renders its alert with a retry control.
     A successful first response renders the referral panel instead and there is nothing
     to retry - which is how the first version of this test failed. */
  let data: any = {success: false};
  await page.addInitScript(() => localStorage.setItem('tsap_lang', 'en'));
  await page.route('**/api/**', r => {
    if (r.request().url().includes('/api/referral/click/')) { calls++; return r.fulfill({json: data}); }
    return r.fulfill({json: {success: true}});
  });
  await page.goto(localeHref('/r/RETRYCODE', lang));
  const alert = page.locator('.mv-partner-workspace [role=alert]');
  await expect(alert).toBeVisible();
  const before = calls;
  expect(before).toBeGreaterThan(0);
  data = {success: true, valid_code: false};
  await alert.getByRole('button').click();
  await expect.poll(() => calls, {timeout: 10000}).toBe(before + 1);
});
