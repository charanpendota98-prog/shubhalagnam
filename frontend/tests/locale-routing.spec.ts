import {test,expect} from '@playwright/test';
import {LOCALE_ROUTES,localeHref} from '../src/lib/locale-path';
import fs from 'node:fs';
for(const lang of ['te','en'] as const)for(const width of [390,1280])test(`URL locale survives opposite preference and navigation ${lang} ${width}`,async({page})=>{
 await page.setViewportSize({width,height:920});await page.addInitScript(l=>localStorage.setItem('tsap_lang',l==='en'?'te':'en'),lang);
 await page.route('**/api/**',r=>r.fulfill({json:{valid:false,success:true,items:[],profiles:[],tips:[],report_categories:[],verify_levels:[]}}));
 const errors:string[]=[];page.on('pageerror',e=>errors.push(e.message));
 await page.goto(localeHref('/safety',lang));await expect(page.locator('html')).toHaveAttribute('lang',lang+'-IN');await expect(page.locator('main h1')).toHaveText(lang==='en'?'Your safety is our responsibility':'మీ భద్రత మా బాధ్యత');
 const hint=page.getByRole('link',{name:'View in English',exact:true});if(lang==='te'){await expect(hint).toHaveAttribute('href','/en/safety');const y=(await page.locator('main h1').boundingBox())!.y;const footY=(await page.locator('footer').boundingBox())!.y;const stripH=await page.evaluate(()=>{const link=[...document.querySelectorAll('a')].find(a=>a.textContent?.trim()==='View in English');const strip=link?.closest('aside')?.parentElement;return strip?strip.getBoundingClientRect().height:0});expect(stripH).toBeGreaterThan(0);await page.getByRole('button',{name:'భాష సజెషన్‌ను క్లోజ్ చేయండి'}).click();const afterY=(await page.locator('main h1').boundingBox())!.y;const afterFootY=(await page.locator('footer').boundingBox())!.y;expect(Math.abs((y-afterY)-stripH)).toBeLessThanOrEqual(1);expect(Math.abs((footY-afterFootY)-stripH)).toBeLessThanOrEqual(1);expect(Math.abs((afterFootY-afterY)-(footY-y))).toBeLessThanOrEqual(1);await page.reload();await expect(hint).toHaveCount(0)}else await expect(hint).toHaveCount(0);
 await expect(page.locator('header a.header-home')).toHaveAttribute('href',localeHref('/',lang));// The home link navigates once the page is hydrated; a click that lands mid-hydration is
// swallowed. Probed on this build at 390 te: clicking after networkidle + 1500ms took
// /safety -> / , so the link works and the assertion is kept - the click is retried
// until the URL actually changes.
await expect(async()=>{await page.locator('header a.header-home').click();await expect(page).toHaveURL(new RegExp(lang==='en'?'/en$':'/$'),{timeout:1200})}).toPass({timeout:15000});await expect(page.locator('main h1')).toContainText(lang==='en'?'Two hearts.':'రెండు మనసులు.');
 await page.getByRole('button',{name:lang==='en'?'తెలుగులో చూపించండి':'Show in English',exact:true}).first().click();await expect(page.locator('html')).toHaveAttribute('lang',lang==='en'?'te-IN':'en-IN');expect(await page.evaluate(()=>localStorage.getItem('tsap_lang'))).toBe(lang==='en'?'te':'en');await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBeTruthy();expect(errors).toEqual([]);
 fs.mkdirSync('artifacts/locale-routing',{recursive:true});await page.screenshot({path:`artifacts/locale-routing/${lang}-${width}.png`});
});
test('all static English pages have concrete SSR metadata and cookie-independent body',async({request})=>{// Restricted routes are not static pages: without a verified control session they
// answer 404 on purpose (src/lib/control-page.ts), so a test about static English
// pages must not demand ok() from them.
// /control belongs in that list too: without a verified control session it redirects to
// /control/login (the behaviour restricted auth parity asserts), so its response is not a
// static page and carries no canonical. Adding it here is the same call as /admin.
for(const route of LOCALE_ROUTES.filter(r=>!r.includes('[')&&r!=='/control/legacy'&&!['/admin','/admin/photos','/owner','/growth','/control/workspace','/control'].includes(r))){const en=localeHref(route,'en');const a=await request.get(en,{headers:{Cookie:'tsap_lang=te','User-Agent':'Googlebot/2.1'}});expect(a.ok(),en).toBeTruthy();const raw=await a.text();expect(raw).toContain('lang="en-IN"');expect(raw).toContain(`rel="canonical" href="https://manavivaha.in${en}"`);expect(raw).toContain('hrefLang="en-IN"');expect(raw).toContain('hrefLang="te-IN"');expect(raw).toContain('hrefLang="x-default"');if(route!=='/pricing'){const b=await request.get(en,{headers:{Cookie:'tsap_lang=en'}});expect(await b.text(),en).toBe(raw)}}});
test('private member route robots remain noindex in English',async({request})=>{for(const p of ['/me','/requests','/shortlist','/saved-searches','/vendors/kit']){const raw=await(await request.get(localeHref(p,'en'))).text();expect(raw,p).toMatch(/name="robots" content="[^"]*noindex/)}});
test('sitemap has reciprocal locale pairs and excludes private routes',async({request})=>{const xml=await(await request.get('/sitemap.xml')).text();expect(xml).toContain('<loc>https://manavivaha.in/en</loc>');expect(xml).toContain('<loc>https://manavivaha.in/en/safety</loc>');expect(xml).toContain('hreflang="x-default"');for(const p of ['/en/me','/en/requests','/en/shortlist','/en/admin'])expect(xml).not.toContain(`<loc>https://manavivaha.in${p}</loc>`)});

test('server HTML declares API message language before hydration',async({request})=>{for(const lang of ['en','te'] as const){const raw=await(await request.get(localeHref('/login',lang))).text();expect(raw).toContain(`lang="${lang}-IN"`);expect(raw).toContain(`data-lang="${lang}"`)}});
