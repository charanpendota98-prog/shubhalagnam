import {localeHref} from "./locale-href";
import {test,expect} from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
const candidate={tsap_id:'TEST-MODAL',full_name:'Fictional Modal Candidate',age:28,gender:'Bride',district:'Hyderabad',salary:'6 LPA',gothram:'Kashyapa'};
for(const route of ['matches','profile'])for(const lang of ['en','te'])for(const width of [320,390,1280])test(`proposal modal keyboard ${route} ${lang} ${width}`,async({page})=>{
 await page.setViewportSize({width,height:900});await page.addInitScript(l=>localStorage.setItem('tsap_lang',l),lang);
 const writes:string[]=[];const popups:string[]=[];page.on('popup',p=>popups.push(p.url()));
 await page.route('**/api/**',r=>{if(r.request().method()!=='GET')writes.push(r.request().url());const p=new URL(r.request().url()).pathname;return r.fulfill({json:p==='/api/search'?{results:[candidate],total:1,count:1,offset:0,limit:24}:p.startsWith('/api/search/')?{profile:candidate,quality:{}}:{success:true,valid:false,items:[],saved:[]}})});
 // The /matches arm of this test opens the proposal from a card, and a card needs a member
 // session; the profile arm is unaffected by an answered probe.
 await page.route('**/api/auth/verify',r=>r.fulfill({json:{valid:true,tsap_id:'SYN-MODAL'}}));
 await page.goto(localeHref(route==='matches'?'/matches':'/search/TEST-MODAL',lang));await page.waitForLoadState('networkidle');
 const opener=route==='matches'?page.locator('.matches-profile-card').getByRole('button',{name:lang==='en'?/Share on WhatsApp/:/WhatsApp షేర్|వాట్సాప్‌లో పంచుకోండి/}):page.getByRole('button',{name:lang==='en'?/WhatsApp Proposal Share/:/వాట్సాప్ ప్రపోజల్ షేర్/});
 await page.addStyleTag({content:'html,body{scroll-behavior:auto!important}'});await expect(opener).toBeVisible();await expect.poll(()=>writes.filter(x=>!x.endsWith('/api/view')).length).toBe(0);await opener.evaluate((e:HTMLElement)=>e.scrollIntoView({block:"center",behavior:"instant"}));await opener.focus();await expect(opener).toBeFocused();const overflow=await page.evaluate(()=>document.body.style.overflow);await page.keyboard.press('Enter');
 const dialog=page.getByRole('dialog',{name:lang==='en'?'Share WhatsApp Proposal':'వాట్సాప్‌లో పంచుకోండి',exact:true});await expect(dialog).toBeVisible();expect(await dialog.evaluate(e=>e.matches(':modal'))).toBe(true);await expect(dialog).toHaveAttribute('aria-describedby',/.+/);
 const close=dialog.getByRole('button',{name:lang==='en'?'Close':'క్లోజ్ చేయండి',exact:true});await expect(close).toBeFocused();expect(await page.evaluate(()=>document.body.style.overflow)).toBe('hidden');await page.evaluate(()=>new Promise<void>(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r()))));await page.screenshot({path:`artifacts/proposal-modal/modal-${route}-${lang}-${width}.png`});
 await opener.evaluate((e:HTMLElement)=>e.focus());await expect(close).toBeFocused();
 await page.keyboard.press('Shift+Tab');const last=dialog.getByRole('button',{name:lang==='en'?/Open in WhatsApp/:/వాట్సాప్‌లో తెరవండి/});await expect(last).toBeFocused();await page.keyboard.press('Tab');await expect(close).toBeFocused();
 for(let i=0;i<12;i++){await page.keyboard.press('Tab');expect(await dialog.evaluate(d=>d.contains(document.activeElement))).toBe(true)}
 await page.addStyleTag({content:'*,*::before,*::after{animation:none!important;transition:none!important;scroll-behavior:auto!important}'});await expect(last).toBeVisible();const rect=await last.boundingBox();expect(rect!.y+rect!.height).toBeLessThanOrEqual(901);expect(rect!.y).toBeGreaterThanOrEqual(0);expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBe(true);
 
 await page.keyboard.press('Escape');await expect(dialog).not.toBeVisible();await expect(opener).toBeFocused();expect(await page.evaluate(()=>document.body.style.overflow)).toBe(overflow);
 await page.keyboard.press('Enter');await expect(dialog).toBeVisible();await expect(close).toBeFocused();await close.click();await expect(dialog).not.toBeVisible();await expect(opener).toBeFocused();expect(await page.evaluate(()=>document.body.style.overflow)).toBe(overflow);expect(writes.filter(x=>!x.endsWith('/api/view'))).toEqual([]);expect(writes.filter(x=>x.endsWith('/api/view')).length).toBeLessThanOrEqual(route==='profile'?1:0);expect(popups).toEqual([]);
});
test('proposal modal is named and has no serious accessibility violations',async({page})=>{
 await page.addInitScript(()=>localStorage.setItem('tsap_lang','en'));await page.route('**/api/**',r=>r.fulfill({json:r.request().url().includes('/api/search?')?{results:[candidate],total:1,count:1,offset:0,limit:24}:{success:true,valid:false}}));// It used to open the card's proposal dialog as a visitor; a signed-out visitor receives
 // no cards at all, so the fixture answers the session probe as a member.
 await page.route('**/api/auth/verify',r=>r.fulfill({json:{valid:true,tsap_id:'SYN-MODAL'}}));await page.goto(localeHref('/matches',"en"));await page.locator('.matches-profile-card').getByRole('button',{name:/Share on WhatsApp/}).click();await expect(page.getByRole('dialog')).toBeVisible();const a=await new AxeBuilder({page}).include('dialog').analyze();expect(a.violations.filter(v=>['serious','critical'].includes(v.impact||''))).toEqual([]);
});
