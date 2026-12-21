import {localeHref} from "./locale-href";
import {test,expect} from '@playwright/test';import fs from 'node:fs';
for(const lang of ['en','te'])for(const width of [320,390,1280])test(`saved search uncertain retry ${lang} ${width}`,async({page})=>{
 fs.mkdirSync('artifacts/saved-search-retry',{recursive:true});await page.setViewportSize({width,height:900});await page.addInitScript(l=>localStorage.setItem('tsap_lang',l),lang);const attempts:{request_id:string,name:string}[]=[];let first=true;const errors:string[]=[];page.on('pageerror',e=>errors.push(String(e)));
 await page.route('**/api/**',r=>{const path=new URL(r.request().url()).pathname;if(path==='/api/auth/verify')return r.fulfill({json:{valid:true,tsap_id:'COOKIE_OWNER'}});if(path==='/api/saved-searches'&&r.request().method()==='POST'){const body=r.request().postDataJSON();attempts.push(body);if(first){first=false;return r.abort('failed')}return r.fulfill({json:{success:true,search:{...body,search_id:'SRCH-00001',alert:false}}})}if(path.startsWith('/api/saved-searches/'))return r.fulfill({json:{searches:[]}});return r.fulfill({json:{rows:[],total:0,saved:[],items:[],profiles:[]}})});
 await page.goto(localeHref('/matches?district=Hyderabad',lang));const begin=page.getByRole('button',{name:lang==='en'?'Save current search':'ప్రస్తుత వెతుకుడును సేవ్ చేయండి',exact:true});await begin.click();const save=page.getByRole('button',{name:lang==='en'?'Save privately':'ప్రైవేట్‌గా సేవ్ చేయండి',exact:true});await save.click();const notice=page.getByRole('dialog').getByText(lang==='en'?'Could not confirm the search was saved. Retrying with the same name and filters is safe.':'Search సేవ్ అయ్యిందో కన్ఫర్మ్ చేయలేకపోయాం. ఇదే పేరుతో, ఇదే filtersతో మళ్లీ ప్రయత్నించడం సురక్షితం.',{exact:true});await expect(notice).toBeVisible();await expect(save).toBeEnabled();await page.screenshot({path:`artifacts/saved-search-retry/uncertain-${lang}-${width}.png`});await save.click();await expect(save).toHaveCount(0);
 // It used to assert the attempt count the instant the dialog closed, which raced the
 // POST: the dialog could be gone before the retry request had been recorded, so the
 // same test passed three times standalone and failed once in CI. The product behaviour
 // is correct and deliberate - the retry is a dialog the member confirms, and it carries
 // the same request_id - so this waits for the condition with the existing timeout as
 // the ceiling, and the assertions themselves are unchanged.
 await expect.poll(()=>attempts.length,{timeout:10000}).toBe(2);expect(attempts[0].request_id).toBeTruthy();expect(attempts[1].request_id).toBe(attempts[0].request_id);
 await begin.click();await save.click();await expect(save).toHaveCount(0);
 await expect.poll(()=>attempts.length,{timeout:10000}).toBe(3);expect(attempts[2].request_id).not.toBe(attempts[0].request_id);expect(errors).toEqual([]);expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBeTruthy();
});
