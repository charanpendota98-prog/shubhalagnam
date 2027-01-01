import {localeHref} from "./locale-href";
import {test,expect} from './fixtures/api-stub-guard';import fs from 'node:fs';
const routes=['/','/about','/safety','/privacy','/terms','/pelli-choopulu','/register','/login','/districts','/castes','/stories','/verify','/shortlist','/requests'];
for(const route of [...routes,'/pricing'])test(`crawler main ${route==='/pricing'?'dynamic pricing':'static'} includes real content ${route}`,async({browser,baseURL,request})=>{const response=await request.get(route,{headers:{'User-Agent':'Googlebot/2.1 (+http://www.google.com/bot.html)'}});expect(response.ok()).toBe(true);const raw=await response.text();const main=raw.match(/<main\b[^>]*>([\s\S]*?)<\/main>/)?.[1]||'';expect(main).toMatch(/<h1\b/);expect(main.replace(/<[^>]+>/g,'').length).toBeGreaterThan(100);expect(main).not.toContain('పేజీ సిద్ధమవుతోంది');const c=await browser.newContext({javaScriptEnabled:false,userAgent:'Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)'});const p=await c.newPage();await p.goto(baseURL+route);await expect(p.locator('main h1')).toBeVisible();await expect(p.locator('main')).not.toHaveAttribute('aria-busy','true');expect((await p.locator('main').innerText()).length).toBeGreaterThan(100);await expect(p.locator('main')).not.toContainText('పేజీ సిద్ధమవుతోంది');await c.close()});
for(const lang of ['te','en'])for(const width of [390,1280])test(`static shell visible layout ${lang} ${width}`,async({page})=>{await page.setViewportSize({width,height:920});await page.addInitScript(l=>localStorage.setItem('tsap_lang',l),lang);await page.route('**/api/**',r=>r.fulfill({json:{success:true,valid:false,tips:[],items:[],profiles:[],report_categories:[],verify_levels:[]}}));for(const route of ['/','/safety','/login','/shortlist']){await page.goto(localeHref(route,lang));await expect(page.locator('main h1')).toBeVisible();await expect(page.getByRole('button',{name:lang==='en'?'Show in English':'తెలుగులో చూపించండి',exact:true}).first()).toHaveAttribute('aria-pressed','true');expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBe(true);fs.mkdirSync('artifacts/static-shell',{recursive:true});await page.screenshot({path:`artifacts/static-shell/${route.slice(1)||'home'}-${lang}-${width}.png`})}});

for(const lang of ['te','en'])for(const width of [390,1280])test(`signed-out shortlist loading stays private ${lang} ${width}`,async({page})=>{
 await page.setViewportSize({width,height:920});await page.addInitScript(l=>{localStorage.setItem('tsap_lang',l);localStorage.setItem('tsap_id','FICTIONAL-STALE-SHORTLIST')},lang);
 let release!:()=>void;const wait=new Promise<void>(r=>release=r);let savedReads=0;
 await page.route('**/api/**',async r=>{if(new URL(r.request().url()).pathname==='/api/saved/FICTIONAL-STALE-SHORTLIST'){savedReads++;await wait;return r.fulfill({status:401,json:{detail:'Unauthorized'}})}return r.fulfill({json:{valid:false,success:true,items:[],profiles:[]}})});
 await page.goto(localeHref('/shortlist',lang));await expect.poll(()=>savedReads).toBe(1);await expect(page.locator('main h1')).toBeVisible();await expect(page.locator('main')).toContainText(lang==='en'?'Loading your shortlist.':'మీ షార్ట్‌లిస్ట్ లోడ్ అవుతోంది.');expect(await page.locator('main a[href^="/search/"]').count()).toBe(0);fs.mkdirSync('artifacts/static-shell',{recursive:true});await page.screenshot({path:`artifacts/static-shell/shortlist-loading-${lang}-${width}.png`});release();await expect(page.locator(`.mv-discovery-workspace a[href="${localeHref("/login",lang)}"]`)).toBeVisible();await page.screenshot({path:`artifacts/static-shell/shortlist-guest-${lang}-${width}.png`});expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBe(true)
});
for(const lang of ['te','en'])test(`shortlist without saved ID shows guest gate without private read ${lang}`,async({page})=>{
 await page.addInitScript(l=>localStorage.setItem('tsap_lang',l),lang);let savedReads=0;
 await page.route('**/api/**',r=>{if(new URL(r.request().url()).pathname.startsWith('/api/saved/'))savedReads++;return r.fulfill({json:{valid:false,success:true,items:[],profiles:[]}})});
 await page.goto(localeHref('/shortlist',lang));await expect(page.locator(`.mv-discovery-workspace a[href="${localeHref("/login",lang)}"]`)).toBeVisible();await expect(page.locator('main')).not.toContainText(lang==='en'?'Loading your shortlist.':'మీ షార్ట్‌లిస్ట్ లోడ్ అవుతోంది.');expect(savedReads).toBe(0);expect(await page.locator('main a[href^="/search/"]').count()).toBe(0)
});

for (const [route, title] of [['/register','మీ ఉచిత ప్రొఫైల్ సృష్టించండి'], ['/en/register','Create your free profile']]) {
  test(`registration first paint is the real wizard ${route}`, async ({ browser, baseURL }) => {
    const context = await browser.newContext({ javaScriptEnabled: false });
    try {
      const page = await context.newPage();
      await page.goto(`${baseURL}${route}`);
      await expect(page.locator('main h1')).toHaveText(title, { timeout: 2500 });
      await expect(page.locator('main .mv-register-workspace')).toBeVisible();
    } finally {
      await context.close();
    }
  });
}

/* /me is member-only, so "does a crawler get a hundred characters of main" was
   never the right question. It asked the crawler to see an account page, which
   is the behaviour the signed-out-shell change removed on purpose. The question
   that matters has two halves, and both are asserted here: the crawler must see
   NO member data, and it must still see something a person could act on. */
test('crawler gets the login prompt and no member data on /me',async({request})=>{
 const response=await request.get('/me',{headers:{'User-Agent':'Googlebot/2.1 (+http://www.google.com/bot.html)'}});
 expect(response.ok()).toBe(true);
 const raw=await response.text();
 const main=raw.match(/<main\b[^>]*>([\s\S]*?)<\/main>/)?.[1]||'';
 expect(main).toMatch(/<h1\b/);
 for(const member of ['Hide profile','ప్రొఫైల్ దాచు','Logout','లాగౌట్'])expect(main,`member control ${member} in the bytes`).not.toContain(member);
 expect(main.replace(/<[^>]+>/g,'').trim().length,`/me served the heading and nothing to act on`).toBeGreaterThan(100);
});

/* The defect the signed-out shell introduced, made deliberate: a page whose main
   holds a heading and nothing else is a blank card under a title. A crawler and a
   visitor without JavaScript see exactly that, so the length of main must never
   be the length of its own heading. */
for(const route of [...routes,'/me','/pricing'])test(`main has content under its heading ${route}`,async({request})=>{
 const response=await request.get(route,{headers:{'User-Agent':'Googlebot/2.1 (+http://www.google.com/bot.html)'}});
 expect(response.ok()).toBe(true);
 const raw=await response.text();
 const main=raw.match(/<main\b[^>]*>([\s\S]*?)<\/main>/)?.[1]||'';
 const text=main.replace(/<[^>]+>/g,'').replace(/\s+/g,' ').trim();
 const heading=(main.match(/<h1\b[^>]*>([\s\S]*?)<\/h1>/)?.[1]||'').replace(/<[^>]+>/g,'').replace(/\s+/g,' ').trim();
 if(!heading)return;
 expect(text.length,`${route} served its heading with nothing under it`).toBeGreaterThan(heading.length+40);
});
