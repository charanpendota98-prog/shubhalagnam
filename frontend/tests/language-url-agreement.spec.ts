import {test,expect,type Page} from '@playwright/test';

/**
 * THE ADDRESS, THE LANGUAGE, THE TITLE AND THE TEXT MUST AGREE.
 *
 * Measured on the live site on 18 December: a visitor who tapped the Telugu pill and
 * then opened /en kept the /en address, read Telugu, and carried lang="te-IN" - the
 * stored choice was applied client-side after hydration and overrode the route. The
 * other direction was just as wrong: with English stored, / served English text and
 * lang="en-IN" at the Telugu address, with the Telugu title left in the tab.
 *
 * The four states below are the whole contract, and each one is read as a single
 * snapshot of url + lang + title + first heading, so a future change cannot move the
 * text without moving the address, or move the address without moving the title.
 *
 * A stored preference may move a visitor from / to /en - that is the one direction it
 * is allowed to act in - and it must never do the reverse: /en is an explicit request
 * for English and outranks the preference.
 */

const ORIGIN = process.env.VISUAL_BASE_URL || `http://127.0.0.1:${process.env.VISUAL_PORT || 3100}`;

const EN_HOME = {lang:'en-IN', title:'Telugu Matrimony & Matchmaking', h1:'Marriage alliances.'};
const TE_HOME = {lang:'te-IN', title:'తెలుగు మ్యాట్రిమోనీ', h1:'పెళ్లి సంబంధాలు.'};

/** A language preference as the site really stores it: the localStorage copy the client
 *  reads and the cookie the server can read. Both are set before the first request, so
 *  this is a returning visitor, not a switch that happens mid-page. */
async function prefer(page:Page,lang:'te'|'en'){
  await page.context().addCookies([{name:'mv_lang',value:lang,url:ORIGIN}]);
  await page.addInitScript(value=>{try{localStorage.setItem('tsap_lang',value);}catch{}},lang);
}

async function quietApi(page:Page){
  await page.route('**/api/**',r=>r.fulfill({json:{success:true,valid:false,items:[],profiles:[],total:0,plans:[],password_login:true,phone_otp:false,passkeys_configured:false,email_recovery_configured:true}}));
}

/** Wait until the client tree owns the page. The defect this spec exists for only
 *  appeared after hydration, so a snapshot taken earlier would have missed it. */
async function hydrated(page:Page){
  await expect.poll(()=>page.evaluate(()=>Boolean((window as unknown as {__mvLangEarly?:unknown}).__mvLangEarly)),{timeout:15000}).toBe(false);
}

/** One atomic read of the four things that must agree. */
async function documentState(page:Page){
  return page.evaluate(()=>({
    path:window.location.pathname,
    lang:document.documentElement.lang,
    title:document.title,
    h1:(document.querySelector('h1')?.textContent||'').replace(/\s+/g,' ').trim(),
  }));
}

const states=[
  {name:'no preference, /en',path:'/en',preference:null,expect:{path:'/en',...EN_HOME}},
  {name:'no preference, /',path:'/',preference:null,expect:{path:'/',...TE_HOME}},
  {name:'a Telugu preference, /en',path:'/en',preference:'te',expect:{path:'/en',...EN_HOME}},
  {name:'an English preference, /',path:'/',preference:'en',expect:{path:'/en',...EN_HOME}},
] as const;

for(const state of states)test(`url lang title and text agree: ${state.name}`,async({page})=>{
  await quietApi(page);
  if(state.preference)await prefer(page,state.preference);
  await page.goto(state.path,{waitUntil:'domcontentloaded'});
  await expect(page.locator('h1').first()).toBeVisible({timeout:20000});
  await hydrated(page);

  const now=await documentState(page);
  expect(now.path,'the address').toBe(state.expect.path);
  expect(now.lang,'documentElement.lang').toBe(state.expect.lang);
  expect(now.title,'document.title').toContain(state.expect.title);
  expect(now.h1,'the first heading').toContain(state.expect.h1);
});

test('an English preference moves / to /en once, and /en never bounces back',async({page})=>{
  await quietApi(page);
  await prefer(page,'en');
  await page.goto('/');
  await expect(page).toHaveURL(u=>u.pathname==='/en',{timeout:20000});
  await hydrated(page);
  // No loop in either direction: the English address stays the English address for a
  // visitor whose stored preference is English.
  await page.reload({waitUntil:'domcontentloaded'});
  await expect(page).toHaveURL(u=>u.pathname==='/en',{timeout:20000});
  expect((await documentState(page)).lang).toBe('en-IN');
});

test('a page holding typed work rewrites the address with the language it shows',async({page})=>{
  // The one case that must not navigate: a half-filled form. The choice still has to
  // land somewhere the address can say, so the address is rewritten in place.
  await quietApi(page);
  await page.goto('/login',{waitUntil:'domcontentloaded'});
  await hydrated(page);
  await page.locator('#login-phone').fill('9000000001');
  await page.locator('#login-pw').fill('synthetic-test-only');

  await page.getByRole('button',{name:'Show in English',exact:true}).first().click();
  await expect(page.locator('html')).toHaveAttribute('lang','en-IN');
  await expect(page.locator('#login-pw')).toHaveValue('synthetic-test-only');

  const now=await documentState(page);
  expect(now.path,'the address must say English too').toBe('/en/login');
  expect(now.title).toContain('Member Sign In');
  expect(now.h1.length).toBeGreaterThan(0);
});

test('no-JavaScript requests to both paths are already correct',async({request})=>{
  // The server has to be right on its own: this is what a crawler, a link preview and a
  // browser with scripts blocked actually receive.
  // The ampersand is escaped in the raw document, so the expected title is the one that
  // is actually in the bytes a crawler reads, not the one the DOM decodes to.
  const cases=[
    {path:'/en',html:{lang:'lang="en-IN"',title:'Telugu Matrimony &amp; Matchmaking',h1:'Marriage alliances.'}},
    {path:'/',html:{lang:'lang="te-IN"',title:'తెలుగు మ్యాట్రిమోనీ',h1:'పెళ్లి సంబంధాలు.'}},
  ];
  for(const c of cases){
    const res=await request.get(c.path);
    expect(res.status(),c.path).toBe(200);
    const raw=await res.text();
    expect(raw,c.path).toContain(c.html.lang);
    expect(raw,c.path).toContain(c.html.title);
    expect(raw,c.path).toContain(c.html.h1);
  }
});

test('a stored preference does not change what a scriptless browser receives',async({page})=>{
  // Same two paths, with the preference set and the client chunks blocked: the redirect
  // is decided on the server, so it happens with no JavaScript at all, and a Telugu
  // preference never turns /en into Telugu.
  await page.route('**/_next/static/chunks/**',route=>route.abort());
  for(const c of [
    {preference:'te' as const,path:'/en',expect:{path:'/en',...EN_HOME}},
    {preference:'en' as const,path:'/',expect:{path:'/en',...EN_HOME}},
    {preference:'en' as const,path:'/en',expect:{path:'/en',...EN_HOME}},
  ]){
    await page.context().clearCookies();
    await prefer(page,c.preference);
    await page.goto(c.path,{waitUntil:'domcontentloaded'});
    const now=await documentState(page);
    expect(now.path,`${c.preference} on ${c.path}`).toBe(c.expect.path);
    expect(now.lang,`${c.preference} on ${c.path}`).toBe(c.expect.lang);
    expect(now.title,`${c.preference} on ${c.path}`).toContain(c.expect.title);
    expect(now.h1,`${c.preference} on ${c.path}`).toContain(c.expect.h1);
  }
});
