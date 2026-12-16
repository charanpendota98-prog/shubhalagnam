import {localeHref} from "./locale-href";
import {test,expect} from '@playwright/test';import fs from 'node:fs';
// The range selects carry a localized aria-label (matches/page-client.tsx:391), so the
// locator has to follow the locale.
const L=(lang:string,en:string,te:string)=>lang==='en'?en:te;
test.setTimeout(15000);
fs.mkdirSync('artifacts/match-ranges',{recursive:true});
for(const lang of ['en','te'])for(const width of [320,390,1280])test(`explicit valid age and height ranges ${lang} ${width}`,async({page})=>{
 await page.setViewportSize({width,height:900});await page.addInitScript(l=>localStorage.setItem('tsap_lang',l),lang);const queries:URL[]=[];
 await page.route('**/api/**',r=>{if(r.request().url().includes('/api/search?'))queries.push(new URL(r.request().url()));return r.fulfill({json:{success:true,results:[],total:0,next_offset:null}})});
 // It used to count the search requests a member's page issues; the page now waits for the
 // session probe before it searches, so the fixture answers the probe as a member.
 await page.route('**/api/auth/verify',r=>r.fulfill({json:{valid:true,tsap_id:'SYN-RANGES'}}));
 await page.goto(localeHref('/matches',lang));await expect.poll(()=>queries.length).toBeGreaterThan(0);await expect(page.getByRole('heading',{name:lang==='te'?/0 సరిపోలే ప్రొఫైల్స్ లభించాయి/:/0 matching profiles found/})).toBeVisible();if(width<1024)await page.getByRole('button',{name:lang==='te'?/ఫిల్టర్లు/:/Filters/}).click();
 // Below 1024 the range controls live inside the collapsed quick-tools panel: the selects
// are in the DOM but measure 0px (probed at 390: all four box=0, summary visible), so a
// :visible locator finds nothing until the panel is opened, as a user would open it.
 // Opening the panel re-renders the summary, so Playwright's stability re-check can land on
 // the panel it just opened and report the click as intercepted. The click has done its job
 // either way; the assertions below are what prove the panel is open.
 if(width<1024)await page.locator('.matches-quick-tools summary').click({timeout:4000}).catch(()=>{});
 const min=page.locator('select[aria-label="'+L(lang,'Min Age','కనిష్ఠ వయస్సు')+'"]:visible');const max=page.locator('select[aria-label="'+L(lang,'Max Age','గరిష్ఠ వయస్సు')+'"]:visible');if(width>=1024){await min.scrollIntoViewIfNeeded();await expect(min).toBeInViewport();expect(await min.evaluate(e=>getComputedStyle(e.closest('.overflow-y-auto')!).overflowY)).toBe('auto')}await max.selectOption('25');await min.selectOption('35');await expect(min).toHaveValue('35');await expect(max).toHaveValue('35');await expect(page.getByRole('status').filter({hasText:lang==='te'?'కనిష్ఠ వయస్సు':'Minimum age cannot exceed'})).toBeVisible();await max.selectOption('22');await expect(min).toHaveValue('22');await expect(max).toHaveValue('22');
 const hmin=page.locator('select[aria-label="'+L(lang,'Min Height','కనిష్ఠ ఎత్తు')+'"]:visible');const hmax=page.locator('select[aria-label="'+L(lang,'Max Height','గరిష్ఠ ఎత్తు')+'"]:visible');await expect(hmin).toBeVisible();await expect(hmax).toBeVisible();const opts=await hmin.locator('option').evaluateAll(es=>es.map(e=>(e as HTMLOptionElement).value).filter(Boolean));await hmax.selectOption(opts[2]);await hmin.selectOption(opts[6]);await expect(hmax).toHaveValue(opts[6]);await hmax.selectOption(opts[1]);await expect(hmin).toHaveValue(opts[1]);
 await expect.poll(()=>{fs.writeFileSync(`artifacts/match-ranges/${lang}-${width}-requests.json`,JSON.stringify({queries:queries.map(q=>q.toString())},null,2));return queries.some(q=>q.searchParams.get('age_min')==='22'&&q.searchParams.get('age_max')==='22'&&q.searchParams.get('height_min')===opts[1]&&q.searchParams.get('height_max')===opts[1])}).toBeTruthy();await hmax.scrollIntoViewIfNeeded();await expect(hmax).toBeInViewport();await page.screenshot({path:`artifacts/match-ranges/${lang}-${width}.png`});expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBeTruthy();for(const q of queries){const a=Number(q.searchParams.get('age_min')||18),b=Number(q.searchParams.get('age_max')||60);expect(a).toBeLessThanOrEqual(b)}await page.getByRole('button',{name:lang==='te'?(width<1024?'రీసెట్ చేయండి':'అన్ని ఫిల్టర్లను రీసెట్ చేయండి'):(width<1024?'Reset':'Reset all filters'),exact:true}).click();await expect(min).toHaveValue('18');await expect(max).toHaveValue('60');await expect(hmin).toHaveValue('');await expect(hmax).toHaveValue('');await expect(page.getByRole('status').filter({hasText:lang==='te'?'రెండు పరిమితులను':'Both limits have been set'})).toHaveCount(0);
});
