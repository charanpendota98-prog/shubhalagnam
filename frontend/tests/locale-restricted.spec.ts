import {test,expect} from '@playwright/test';
import {localeHref} from './locale-href';
import {grantControlSession,SYNTHETIC_CONTROL_SESSION} from './fixtures/control-session';
const paths=['/admin','/admin/photos','/control','/control/workspace','/control/login','/owner','/growth','/review/FICTIONAL-LOCALE-NONEXISTENT'];
for(const path of paths)test(`restricted auth parity ${path}`,async({browser,request})=>{
 const calls:string[][]=[];
 for(const lang of ['te','en']){
  const target=localeHref(path,lang);const raw=await(await request.get(target,{headers:{Cookie:'mv_control_session=FICTIONAL-SESSION-SECRET; tsap_id=PRIVATE-LOCALE-MEMBER; tsap_name=PRIVATE-LOCALE-MEMBER'}})).text();
  expect(raw).toContain(`lang="${lang}-IN"`);expect(raw).toMatch(/name="robots" content="[^"]*noindex/);
  // No seeded credentials or member state may become server-rendered private content.
  for(const marker of ['PRIVATE-LOCALE-MEMBER','fictional-locale@example.invalid','FICTIONAL-SESSION-SECRET'])expect(raw).not.toContain(marker);
  const c=await browser.newContext();await c.addInitScript(()=>{localStorage.setItem('tsap_id','PRIVATE-LOCALE-MEMBER');localStorage.setItem('tsap_name','PRIVATE-LOCALE-MEMBER');localStorage.setItem('tsap_lang','en');});
  const p=await c.newPage();const seen:string[]=[];
  await p.route('**/api/**',r=>{const url=new URL(r.request().url());seen.push(r.request().method()+' '+url.pathname);return r.fulfill({status:401,json:{detail:'Unauthorized'}})});
  await p.goto(target);await p.waitForLoadState('networkidle');await p.waitForResponse(r=>new URL(r.url()).pathname==='/api/support-bot/config',{timeout:4000}).catch(()=>{});await p.waitForLoadState('networkidle');// SupportBot fetches /api/support-bot/config 1500ms after mount; wait for that call itself instead of a fixed sleep, so the two locales' call sets are compared when both are completeit past it so both locale visits record the same calls
  expect(await p.locator('main').innerText()).not.toContain('fictional-locale@example.invalid');
  expect(seen.every(s=>s.startsWith('GET '))).toBeTruthy();
  if(['/admin','/control','/control/workspace'].includes(path))await expect(p).toHaveURL(new RegExp(localeHref('/control/login',lang)+'$'));
  calls.push([...new Set(seen)].sort());await c.close();
 }
 expect(calls[1]).toEqual(calls[0]);
});
test('restricted crawl policies cover both locale variants, never sitemap entries',async({request})=>{
 const robots=await(await request.get('/robots.txt')).text();const sitemap=await(await request.get('/sitemap.xml')).text();
 for(const root of ['/admin','/control','/owner','/growth','/review'])for(const lang of ['te','en']){const p=localeHref(root==='/review'?'/review/FICTIONAL':root,lang).replace('/FICTIONAL','');expect(robots).toContain('Disallow: '+p);expect(sitemap).not.toMatch(new RegExp('<loc>https://manavivaha.in'+p+'(?:/|<)'));}
});

for(const role of ['owner','worker','moderator','support','finance'])test(`restricted authorized role parity ${role}`,async({browser})=>{
 const results=[];
 for(const lang of ['te','en']){
  const c=await browser.newContext(),p=await c.newPage();let writes=0;const calls:string[]=[];
  await p.route('**/api/**',r=>{const path=new URL(r.request().url()).pathname;calls.push(path);if(r.request().method()!=='GET')writes++;return r.fulfill({json:path==='/api/control/me'?{role,username:'FICTIONAL-LOCALE-STAFF',csrf:'FICTIONAL-CSRF'}:path==='/api/control/analytics'?{role,totals:{profiles:0,pending:0,approved:0,rejected:0,with_photo:0,recorded_checks:0,males:0,females:0,open_reports:0,photos_pending:0,interests:0,posts:0},signups:{today:0,last_7d:0,series:[]},top_castes:[],top_states:[],top_districts:[]}:{success:true,items:[],queue:[],count:0,totals:{},growth:{},referrals:{},content:{},channels:{}}})});
  await grantControlSession(p);await p.goto(localeHref('/control',lang));await p.waitForLoadState('networkidle');
  results.push({calls:[...new Set(calls)].sort(),ownerRegion:await p.getByRole('region',{name:'Owner command center'}).count(),writes});await c.close();
 }
 expect(results[1]).toEqual(results[0]);expect(results[0].writes).toBe(0);expect(results[0].ownerRegion).toBe(role==='owner'?1:0);
});

for(const lang of ['te','en'])test(`review language keeps document and counted read ${lang}`,async({page})=>{
 let reads=0;await page.route('**/api/**',r=>{if(new URL(r.request().url()).pathname.startsWith('/api/review-links/')){reads++;return r.fulfill({json:{success:true,profile:{first_name:'FICTIONAL LOCALE REVIEW'},views_remaining:3}})}return r.fulfill({json:{valid:false,items:[]}})});
 await page.goto(localeHref('/review/FICTIONAL-LOCALE',lang));await expect(page.locator('h1')).toContainText('FICTIONAL');const url=page.url();await page.evaluate(()=>{(window as any).__sameReviewDocument=true});
 await page.getByRole('button',{name:lang==='te'?'Show in English':'తెలుగులో చూపించండి',exact:true}).click();await expect(page.locator('html')).toHaveAttribute('lang',lang==='te'?'en-IN':'te-IN');await expect(page.locator('h1')).toContainText('FICTIONAL');expect(page.url()).toBe(url);expect(await page.evaluate(()=>(window as any).__sameReviewDocument)).toBe(true);expect(reads).toBe(1);
});
for(const lang of ['te','en'])test(`referral language does not repeat attributed click ${lang}`,async({page})=>{
 let posts=0;await page.route('**/api/**',r=>{if(new URL(r.request().url()).pathname.startsWith('/api/referral/click/')){posts++;return r.fulfill({json:{success:true,valid_code:false}})}return r.fulfill({json:{valid:false,items:[]}})});await page.goto(localeHref('/r/FICTIONAL-LOCALE',lang));await expect.poll(()=>posts).toBe(1);const url=page.url();await page.getByRole('button',{name:lang==='te'?'Show in English':'తెలుగులో చూపించండి',exact:true}).click();await expect(page.locator('html')).toHaveAttribute('lang',lang==='te'?'en-IN':'te-IN');expect(page.url()).toBe(url);expect(posts).toBe(1);
});

// The negative case above proves the gate blocks. This proves it does not
// over-block: a session the verifier accepts must still reach the dashboard, or
// a change to the extracted cookie verification could lock the owner out of his
// own admin panel and every other assertion here would stay green.
for(const lang of ['te','en'])test(`verified control session still reaches the dashboard ${lang}`,async({request})=>{
 const target=localeHref('/admin',lang);
 const response=await request.get(target,{headers:{Cookie:`mv_control_session=${SYNTHETIC_CONTROL_SESSION}`}});
 expect(response.status(),target).toBe(200);
 const raw=await response.text();
 expect(raw).toContain(`lang="${lang}-IN"`);
 expect(raw).not.toContain(lang==='en'?'This page was not found':'ఈ పేజీ దొరకలేదు');
});
