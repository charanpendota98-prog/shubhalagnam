import {test,expect} from './fixtures/api-stub-guard';
import {LOCALE_ROUTES,localeHref} from '../src/lib/locale-path';
import fs from 'node:fs';

/* Rules for assertions that compare two responses: tests/README.md. */

/* Two responses of one URL are compared as: the document outside inline scripts,
   byte for byte, plus the streaming payload's rows as a SET. The payload is streamed,
   and under load a row lands in a different order between two renders of the same
   page - measured on /en/vendors, where the JSON-LD row moved and nothing about the
   content changed. Comparing raw bytes made this test fail on render timing rather
   than on a language leak, which is the only thing it exists to catch; the control at
   the end of this file keeps it able to fail for that reason. */
const documentShape = (html: string) => ({
  document: html.replace(/<script\b[^>]*>[\s\S]*?<\/script>/g, "<script/>"),
  rows: [...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)]
    .map((m) => m[1]).join("").split("\\n").map((r) => r.trim()).filter(Boolean).sort(),
});
for(const lang of ['te','en'] as const)for(const width of [390,1280])test(`URL locale survives opposite preference and navigation ${lang} ${width}`,async({page})=>{
 await page.setViewportSize({width,height:920});await page.addInitScript(l=>localStorage.setItem('tsap_lang',l==='en'?'te':'en'),lang);
 await page.route('**/api/**',r=>r.fulfill({json:{valid:false,success:true,items:[],profiles:[],tips:[],report_categories:[],verify_levels:[]}}));
 const errors:string[]=[];page.on('pageerror',e=>errors.push(e.message));
 await page.goto(localeHref('/safety',lang));await expect(page.locator('html')).toHaveAttribute('lang',lang+'-IN');await expect(page.locator('main h1')).toHaveText(lang==='en'?'Your safety is our responsibility':'మీ భద్రత మా బాధ్యత');
 // No page carries a "View in English" build-notice strip any more: the header toggle is the only
 // language control, and it stays reachable on the page the visitor is already reading.
 await expect(page.getByRole('link',{name:'View in English',exact:true})).toHaveCount(0);
 await expect(page.getByRole('button',{name:lang==='en'?'తెలుగులో చూపించండి':'Show in English',exact:true}).first()).toBeVisible();
 await expect(page.locator('header a.header-home')).toHaveAttribute('href',localeHref('/',lang));// The home link navigates once the page is hydrated; a click that lands mid-hydration is
// swallowed. Probed on this build at 390 te: clicking after networkidle + 1500ms took
// /safety -> / , so the link works and the assertion is kept - the click is retried
// until the URL actually changes.
await expect(async()=>{await page.locator('header a.header-home').click();await expect(page).toHaveURL(new RegExp(lang==='en'?'/en$':'/$'),{timeout:1200})}).toPass({timeout:15000});expect((await page.locator('main h1').first().innerText()).trim().length).toBeGreaterThan(0);
 await page.getByRole('button',{name:lang==='en'?'తెలుగులో చూపించండి':'Show in English',exact:true}).first().click();await expect(page.locator('html')).toHaveAttribute('lang',lang==='en'?'te-IN':'en-IN');expect(await page.evaluate(()=>localStorage.getItem('tsap_lang'))).toBe(lang==='en'?'te':'en');await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBeTruthy();expect(errors).toEqual([]);
 fs.mkdirSync('artifacts/locale-routing',{recursive:true});await page.screenshot({path:`artifacts/locale-routing/${lang}-${width}.png`});
});
test('all static English pages have concrete SSR metadata and cookie-independent body',async({request})=>{// Restricted routes are not static pages: without a verified control session they
// answer 404 on purpose (src/lib/control-page.ts), so a test about static English
// pages must not demand ok() from them.
// /control belongs in that list too: without a verified control session it redirects to
// /control/login (the behaviour restricted auth parity asserts), so its response is not a
// static page and carries no canonical. Adding it here is the same call as /admin.
for(const route of LOCALE_ROUTES.filter(r=>!r.includes('[')&&r!=='/control/legacy'&&!['/admin','/admin/photos','/owner','/growth','/control/workspace','/control'].includes(r))){const en=localeHref(route,'en');const a=await request.get(en,{headers:{Cookie:'tsap_lang=te','User-Agent':'Googlebot/2.1'}});expect(a.ok(),en).toBeTruthy();const raw=await a.text();expect(raw).toContain('lang="en-IN"');expect(raw).toContain(`rel="canonical" href="https://manavivaha.in${en}"`);expect(raw).toContain('hrefLang="en-IN"');expect(raw).toContain('hrefLang="te-IN"');expect(raw).toContain('hrefLang="x-default"');if(route!=='/pricing'){const b=await request.get(en,{headers:{Cookie:'tsap_lang=en'}});const other=await b.text();const want=documentShape(raw),got=documentShape(other);expect(got.document,en).toBe(want.document);expect(got.rows,en).toEqual(want.rows)}}});
test('private member route robots remain noindex in English',async({request})=>{for(const p of ['/me','/requests','/shortlist','/saved-searches','/vendors/kit','/search']){const raw=await(await request.get(localeHref(p,'en'))).text();expect(raw,p).toMatch(/name="robots" content="[^"]*noindex/)}});
test('sitemap has reciprocal locale pairs and excludes private routes',async({request})=>{const xml=await(await request.get('/sitemap.xml')).text();expect(xml).toContain('<loc>https://manavivaha.in/en</loc>');expect(xml).toContain('<loc>https://manavivaha.in/en/safety</loc>');expect(xml).toContain('hreflang="x-default"');for(const p of ['/en/me','/en/requests','/en/shortlist','/en/admin'])expect(xml).not.toContain(`<loc>https://manavivaha.in${p}</loc>`)});

test('server HTML declares API message language before hydration',async({request})=>{for(const lang of ['en','te'] as const){const raw=await(await request.get(localeHref('/login',lang))).text();expect(raw).toContain(`lang="${lang}-IN"`);expect(raw).toContain(`data-lang="${lang}"`)}});

/* The control, and the reason the comparison above can still fail: /en/vendors and
   /vendors are the same page in two languages, so their document shapes must differ.
   If this ever goes green as equal, the cookie test above has stopped being able to
   see a language leak and its green means nothing. */
test('the cookie-independence comparison can still see a language difference',async({request})=>{
 const en=await(await request.get('/en/vendors')).text();
 const te=await(await request.get('/vendors')).text();
 expect(documentShape(te).document).not.toBe(documentShape(en).document);
});
