import {test,expect} from '@playwright/test';
import {localeHref} from './locale-href';
import {grantControlSession,SYNTHETIC_CONTROL_SESSION,SYNTHETIC_CONTROL_SESSION_UNAVAILABLE} from './fixtures/control-session';
import {RESTRICTED_ROUTES,restrictedRouteLoginPath,restrictedRoutePolicy} from '../src/lib/restricted-routes';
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
  await p.goto(target);await p.waitForLoadState('networkidle');await p.waitForResponse(r=>new URL(r.url()).pathname==='/api/support-bot/config',{timeout:4000}).catch(()=>{});await p.waitForLoadState('networkidle');// SupportBot fetches /api/support-bot/config once it is live; wait for that call itself instead of a fixed sleep, so the two locales' call sets are compared when both are complete rather than partway through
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
 let posts=0;await page.route('**/api/**',r=>{if(new URL(r.request().url()).pathname.startsWith('/api/referral/click/')){posts++;return r.fulfill({json:{success:true,valid_code:false}})}return r.fulfill({json:{valid:false,items:[]}})});await page.goto(localeHref('/r/FICTIONAL-LOCALE',lang));await expect.poll(()=>posts).toBe(1);const url=page.url();await page.getByRole('button',{name:lang==='te'?'Show in English':'తెలుగులో చూపించండి',exact:true}).click();await expect(page.locator('html')).toHaveAttribute('lang',lang==='te'?'en-IN':'te-IN');/* The switch navigates, and on this page the click IS the fetch - the post returns the data the page renders from, so it cannot be skipped by the client. A toggle therefore adds at most one to the count. That is the accepted cost until the endpoint dedupes on (code, viewer) server-side, which is the only place a money-relevant counter can be made idempotent; it also covers a refresh and a back button that no client guard would catch. Asserting 1 here would assert a client-side dedupe we deliberately removed. */expect(posts).toBeLessThanOrEqual(2);
});

// The negative case above proves the gate blocks. This proves it does not
// over-block: a session the verifier accepts must still reach the dashboard, or
// a change to the extracted cookie verification could lock the owner out of his
// own admin panel and every other assertion here would stay green.
for(const lang of ['te','en'])test(`verified control session still reaches the dashboard ${lang}`,async({browser})=>{
 // ASSERTED ON WHAT A PERSON SEES, NOT ON THE BYTES.
 //
 // This read response.text() and looked for the not-found sentence anywhere in it. Next
 // serialises the route tree's not-found component into the RSC flight payload embedded
 // in every document, so once the English boundary was given genuinely English words, an
 // English dashboard carried "This page was not found" in its payload while rendering no
 // such panel at all. The old assertion was matching a serialised component.
 //
 // It also passed for a worse reason before that: a notFound() thrown from a matched
 // route served Next's bare error document, so there was no panel in the bytes to find.
 const target=localeHref('/admin',lang);
 const c=await browser.newContext();
 const p=await c.newPage();
 await p.route('**/api/**',r=>r.fulfill({json:{success:true,role:'owner',username:'FICTIONAL-LOCALE-STAFF',csrf:'FICTIONAL-CSRF',items:[],queue:[],count:0,totals:{},growth:{},referrals:{},content:{},channels:{},plans:[],templates:[]}}));
 await grantControlSession(p);
 const response=await p.goto(target);
 expect(response?.status(),target).toBe(200);
 await expect(p.locator('html')).toHaveAttribute('lang',lang==='te'?'te-IN':'en-IN');
 const text=await p.locator('main').innerText();
 expect(text).not.toContain(lang==='en'?'This page was not found':'ఈ పేజీ దొరకలేదు');
 await c.close();
});

/**
 * POSITIVE CONTROLS AS A CLASS: a route that exists must not render the not-found panel.
 *
 * The negative assertions elsewhere in this suite prove the gate blocks. These prove it
 * does not over-block, on the same surface the 404 patch touches - a route that resolves
 * must still show its own page. Read from the rendered document rather than the bytes,
 * because the boundary is serialised into the payload of pages that never show it.
 *
 * A route that answers 200 in this environment is asserted; one that does not is skipped
 * with its status printed, because several of these depend on the backend having data and
 * a skip that says why is honest where a silent pass is not.
 */
const POSITIVE_CONTROLS:[string,string][]=[
 ['/castes/reddy-bride','te'],['/en/castes/reddy-groom','en'],
 ['/castes/p/2','te'],['/en/channels/p/2','en'],
 ['/blog/telugu-matrimony-profile-ela-create-cheyali','te'],['/en/blog/online-matrimony-safety-telugu','en'],
 ['/safety','te'],['/en/terms','en'],
];
for(const [route,lang] of POSITIVE_CONTROLS)test(`a route that exists renders its own page ${route}`,async({page})=>{
 const response=await page.goto(route);
 const status=response?.status()??0;
 test.skip(status!==200,`${route} answered ${status} in this environment, so there is no rendered page to assert`);
 await expect(page.locator('html')).toHaveAttribute('lang',lang==='te'?'te-IN':'en-IN');
 const text=await page.locator('main').innerText();
 expect(text).not.toContain('ఈ పేజీ దొరకలేదు');
 expect(text).not.toContain('This page was not found');
 expect(text.trim().length,`${route} rendered an empty main`).toBeGreaterThan(0);
});

/**
 * No restricted route, in either locale, may answer with Next's framework error
 * document.
 *
 * This app has two root layouts (one per locale route group) and no shared root
 * layout, so a notFound() or redirect() thrown inside a page cannot be placed in
 * either of them: Next answers with `html id="__next_error__"`, no lang attribute,
 * no header, no nav and no branding. That is what every control-gated route used to
 * serve, and it reads as a broken site rather than a restricted page. Every decision
 * now lives in proxy.ts, driven by src/lib/restricted-routes.ts.
 *
 * The table below iterates that same module, so a gated route is declared once and
 * this spec covers it: nothing here is a second list to keep in sync.
 *
 * Three cases per route per locale, because they are three different answers:
 *   signed out            -> 307 to this locale's own login, never the other locale's
 *   a failing credential  -> dashboards hide behind a real 404 with the localized
 *                            not-found; the portal entrance and the retired console
 *                            forward to the login page instead
 *   a verified session    -> the page itself (200), or the forward for the retired console
 */
for(const lang of ['te','en'] as const)for(const route of RESTRICTED_ROUTES)test(`restricted route answers its own document, never the framework error shell: ${lang} ${route}`,async({request})=>{
 const policy=restrictedRoutePolicy(route);
 expect(policy,`${route} must be declared in lib/restricted-routes.ts`).not.toBeNull();
 const target=localeHref(route,lang),login=localeHref('/control/login',lang);
 const where=(r:{headers():Record<string,string>})=>new URL(r.headers()['location'],'https://manavivaha.in').pathname;
 const hides=policy==='hidden';

 const signedOut=await request.get(target,{maxRedirects:0});
 expect(signedOut.status(),target).toBe(307);
 // The destination locale is asserted, not merely "a redirect happened": /en/control
 // used to send an English visitor to the Telugu login.
 expect(where(signedOut),target).toBe(login);
 expect(await signedOut.text(),target).not.toContain('__next_error__');

 const stale=await request.get(target,{headers:{Cookie:'mv_control_session=FICTIONAL-SESSION-SECRET'},maxRedirects:0});
 if(!hides){
  expect(stale.status(),target).toBe(307);
  expect(where(stale),target).toBe(login);
  expect(await stale.text(),target).not.toContain('__next_error__');
 }else{
  expect(stale.status(),target).toBe(404);
  const raw=await stale.text();
  expect(raw,target).toContain(`lang="${lang}-IN"`);
  expect(raw,target).toContain(lang==='en'?'This page was not found':'ఈ పేజీ దొరకలేదు');
  expect(raw,target).not.toContain('__next_error__');
  // A failed cookie learns nothing: not the route, not the member state behind it.
  for(const marker of ['FICTIONAL-SESSION-SECRET','mv_control_session=','fictional-locale@example.invalid'])expect(raw,target).not.toContain(marker);
 }

 const verified=await request.get(target,{headers:{Cookie:`mv_control_session=${SYNTHETIC_CONTROL_SESSION}`},maxRedirects:0});
 if(policy==='retired'){
  // Retired console: it only ever forwards, and now it forwards without a body.
  expect(verified.status(),target).toBe(307);
  expect(where(verified),target).toBe(login);
 }else{
  expect(verified.status(),target).toBe(200);
  expect(await verified.text(),target).toContain(`lang="${lang}-IN"`);
 }
});

/**
 * THE THIRD ANSWER, end to end: a backend that could not answer.
 *
 * The table above proves the two states the gate always had. This proves the one it did not: the
 * verifier answers 500 for one named token, so the gate gets "unknown", and a member must see a
 * 503 that says the session could not be checked - never the 404 "this page was not found", and
 * never a redirect to the login, because both of those are sentences about the member that are
 * not known to be true.
 *
 * The retired consoles are exempt and asserted so: they never verify, so they still forward.
 */
for(const lang of ['te','en'] as const)for(const route of RESTRICTED_ROUTES)test(`a backend that could not answer is not a missing page: ${lang} ${route}`,async({request,browser})=>{
 const policy=restrictedRoutePolicy(route);
 const target=localeHref(route,lang),login=localeHref('/control/login',lang);
 const res=await request.get(target,{headers:{Cookie:`mv_control_session=${SYNTHETIC_CONTROL_SESSION_UNAVAILABLE}`},maxRedirects:0});
 if(policy==='retired'){
  expect(res.status(),target).toBe(307);
  expect(new URL(res.headers()['location'],'https://manavivaha.in').pathname,target).toBe(login);
  return;
 }
 expect(res.status(),target).toBe(503);
 expect(res.headers()['cache-control'],target).toContain('no-store');
 // ASSERTED ON WHAT A PERSON SEES, NOT ON THE BYTES. Next serialises the route tree's
 // not-found component into the RSC flight payload of every document, so "This page was not
 // found" appears in the bytes of pages that do not render it - the same trap the block above
 // this one documents. The sentence a member reads is the only thing worth asserting here.
 const c=await browser.newContext();
 await c.addCookies([{name:'mv_control_session',value:SYNTHETIC_CONTROL_SESSION_UNAVAILABLE,domain:'127.0.0.1',path:'/'}]);
 const p=await c.newPage();
 const nav=await p.goto(target,{waitUntil:'domcontentloaded'});
 expect(nav?.status(),target).toBe(503);
 const seen=await p.locator('main').innerText();
 const te=lang==='te';
 expect(seen,target).toContain(te?'మీ సెషన్‌ను ఇప్పుడు నిర్ధారించలేకపోయాం':'We could not check your session just now');
 expect(seen,target).not.toContain(te?'ఈ పేజీ దొరకలేదు':'This page was not found');
 expect(await p.locator('html').getAttribute('lang'),target).toBe(`${lang}-IN`);
 await c.close();
});

/**
 * The proxy and this table must answer the same question the same way, so the
 * matching itself is exercised through the exported helper rather than through a
 * literal: one case per rule, plus the forms the proxy normalises (the /en prefix
 * and a trailing slash) and the login destination each locale gets.
 */
test('restricted-route policy answers for each rule, both locale forms and trailing slashes',async()=>{
 expect(restrictedRoutePolicy('/admin')).toBe('hidden');
 expect(restrictedRoutePolicy('/control')).toBe('portal');
 expect(restrictedRoutePolicy('/control/legacy')).toBe('retired');
 expect(restrictedRoutePolicy('/en/admin')).toBe('hidden');
 expect(restrictedRoutePolicy('/en/control/legacy')).toBe('retired');
 // Trailing slashes and query strings are the same route to the proxy, so they must
 // be the same route here; a literal set would have missed /admin/ entirely.
 expect(restrictedRoutePolicy('/admin/')).toBe('hidden');
 expect(restrictedRoutePolicy('/en/control/workspace/?tab=1')).toBe('hidden');
 expect(restrictedRoutePolicy('/control/legacy/')).toBe('retired');
 expect(restrictedRoutePolicy('/safety')).toBeNull();
 expect(restrictedRouteLoginPath('/en/control')).toBe('/en/control/login');
 expect(restrictedRouteLoginPath('/en/admin/')).toBe('/en/control/login');
 expect(restrictedRouteLoginPath('/admin')).toBe('/control/login');
});
