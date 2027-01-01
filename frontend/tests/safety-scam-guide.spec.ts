import {localeHref} from "./locale-href";
import {test,expect} from './fixtures/api-stub-guard';
import AxeBuilder from '@axe-core/playwright';
import fs from 'node:fs';
fs.mkdirSync('artifacts/safety-scam-guide',{recursive:true});
for(const lang of ['en','te'])for(const width of [320,390,1280])test(`safety scam guide ${lang} ${width}`,async({page})=>{
 await page.setViewportSize({width,height:900});
 await page.addInitScript(l=>localStorage.setItem('tsap_lang',l),lang);
 const writes:string[]=[];const errors:string[]=[];page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/api/**',r=>{if(r.request().method()!=='GET')writes.push(r.request().url());const path=new URL(r.request().url()).pathname;return r.fulfill({json:path==='/api/auth/verify'?{valid:false}:path==='/api/safety/tips'?{tips:[],report_categories:[],verify_levels:[]}:{items:[],badges:[],appeals:[]}})});
 await page.goto(localeHref('/safety',lang));
 const g=page.getByTestId('scam-guide');await expect(g).toBeVisible();
 await expect(page.locator('h1')).toHaveCount(1);
 await expect(g.getByRole('heading',{level:2})).toHaveText(lang==='en'?'Common scams and what to do':'సాధారణ మోసాలు మరియు ఏం చేయాలి');
 await expect(g.getByRole('heading',{level:3})).toHaveCount(4);
 await expect(g.getByRole('listitem')).toHaveCount(4);
 await expect(g).toContainText(lang==='en'?'does not ask for a full ID number':'పూర్తి ID నంబర్ అడగదు');// This section warns about scams, so it must never offer verification or hand anyone a
 // form, a field or a way to sign up from inside the warning itself.
 await expect(g.locator('form, input, textarea, select')).toHaveCount(0);
 await expect(g.getByRole('button')).toHaveCount(0);
 await expect(g.locator('a[href]')).toHaveCount(0);
 // Copy that would actually be wrong here: offering a verification form, or telling the
 // reader to verify from this section. The word itself is fine - it is what the warning
 // is about, and the site uses it everywhere else.
 await expect(g).not.toContainText(/own verification form|ఈ సైట్‌లోని ఫారమ్|వెరిఫై చేయండి|verify (it )?here/i);
 if(lang==='te')await expect(g).not.toContainText(/Never share|Do not send/);
 await expect(g.getByText(/\d{6,}/)).toHaveCount(0);
 const ax=await new AxeBuilder({page}).include('[data-testid="scam-guide"]').withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa']).analyze();
 expect(ax.violations.filter(v=>v.impact==='serious'||v.impact==='critical').map(v=>v.id)).toEqual([]);
 const box=await g.boundingBox();expect(box!.width).toBeLessThanOrEqual(width);
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBeTruthy();
 await g.scrollIntoViewIfNeeded();await page.waitForTimeout(200);
 await g.screenshot({path:`artifacts/safety-scam-guide/${lang}-${width}.png`});
 expect(writes).toEqual([]);expect(errors).toEqual([]);
});
