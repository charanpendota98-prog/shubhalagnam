import {localeHref} from "./locale-href";
import {heroH1} from "./hero-h1";
import {test,expect} from './fixtures/api-stub-guard';
import fs from 'node:fs';
const out=process.env.MV_QA_OUTPUT_DIR||'artifacts/current-wedding-hero';fs.mkdirSync(out,{recursive:true});
/** The home hero as of 2026-12-17: one full-bleed wedding scene with a camera-move clip over it,
 * the three communities as cards, then the search. The collage of two jasmine crops is gone. */
for(const lang of ['en','te'])for(const width of [320,390,1280])test(`current wedding hero ${lang} ${width}`,async({page})=>{
 await page.setViewportSize({width,height:960});await page.addInitScript(l=>localStorage.setItem('tsap_lang',l),lang);
 await page.route('**/api/**',r=>r.fulfill({json:{success:true,items:[],rows:[],stories:[],banners:[],ads:[],free_first:3}}));
 const errors:string[]=[];page.on('pageerror',e=>errors.push(e.message));
 for(const reduced of [false,true]){
  // One collector per pass. Sharing it made the reduced-motion pass inherit the motion pass's
  // request and assert an empty array that could never be empty.
  const clips:string[]=[];page.on('request',r=>{if(r.url().endsWith('.mp4'))clips.push(r.url())});
  await page.emulateMedia({reducedMotion:reduced?'reduce':'no-preference'});await page.goto(localeHref('/',lang));
  const hero=page.locator('.wedding-editorial'),title=hero.locator('h1');await expect(hero).toHaveCount(1);await expect(title).toHaveCount(1);const h1=await heroH1(page);expect(h1).not.toBeNull();expect(h1!.text.length).toBeGreaterThan(0);expect(h1!.fontSize).toBeGreaterThanOrEqual(h1!.largest);if(width>=390)expect(h1!.lines).toBeLessThanOrEqual(2);await expect(title).toBeVisible();await page.evaluate(()=>document.fonts.ready);
  expect(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1)).toBe(false);
  await expect(hero.locator(`a[href="${localeHref("/register",lang)}"]`)).toBeVisible();if(width>=768)await expect(hero.locator(`a[href="${localeHref("/matches",lang)}"]`)).toBeVisible();else await expect(hero.locator('.home-search-card__submit')).toBeVisible();
  // The three communities are on the page, one card each, each with real alt text.
  const band=page.locator('.faith-band:visible').first();await expect(band.locator('figure')).toHaveCount(3);
  for(const img of await band.locator('img').all())expect(await img.getAttribute('alt')).toBeTruthy();
  // The still is always there; the clip only when motion is allowed, and then it is one of ours.
  await expect(hero.locator('.hero-bd img.hero-bd__media')).toHaveCount(1);
  const videos=hero.locator('.hero-bd video');
  if(reduced){await expect(videos).toHaveCount(0);expect(clips).toEqual([]);}
  else{await expect(videos).toHaveCount(1);expect(await videos.first().getAttribute('src')).toMatch(/\/editorial\/motion\/home-cinema-(wide|tall)\.mp4$/);}
  // The headline is unreadable if another block's box sits on it, or if it is pushed off screen.
  // The hero photo is a backdrop and is deliberately not in this list; contrast over the photo is
  // measured in hero-artwork.spec.ts. This is the copy-and-controls collision probe that the old
  // collage-caption overlap assertion made, widened to every block the hero now stacks.
  const geometry=await page.evaluate(()=>{
   const hero=document.querySelector('.wedding-editorial') as HTMLElement|null;
   const heading=hero?.querySelector('h1');
   if(!hero||!heading) return {missing:true,hits:[],top:0,bottom:0};
   const t=heading.getBoundingClientRect();
   const visibleBand=[...document.querySelectorAll<HTMLElement>('.faith-band')].find(el=>getComputedStyle(el).display!=='none')??null;
   const candidates:[string,Element|null][]=[
    ['lead',hero.querySelector('.wedding-editorial__lead')],
    ['actions',hero.querySelector('.wedding-editorial__actions')],
    ['terms',hero.querySelector('.wedding-editorial__terms')],
    ['faith-band',visibleBand],
    ['search',hero.querySelector('.wedding-editorial__search')??document.querySelector('.home-search-card')],
   ];
   const area=(a:DOMRect,b:DOMRect)=>Math.max(0,Math.min(a.right,b.right)-Math.max(a.left,b.left))*Math.max(0,Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top));
   const hits:{target:string;area:number}[]=[];
   for(const [name,el] of candidates){
    if(!el) continue;
    const r=el.getBoundingClientRect();
    if(r.width===0||r.height===0) continue;
    const shared=area(t,r);
    if(shared>0) hits.push({target:name,area:Math.round(shared)});
   }
   return {missing:false,hits,top:Math.round(t.top),bottom:Math.round(t.bottom)};
  });
  expect(geometry.missing,`the hero or its headline is missing at ${width}px`).toBe(false);
  expect(geometry.hits,`the headline overlaps another block at ${width}px ${lang} ${reduced?'reduced-motion':'motion'}: ${JSON.stringify(geometry.hits)}`).toEqual([]);
  expect(geometry.top,`the headline starts above the top of the screen at ${width}px`).toBeGreaterThanOrEqual(0);
  expect(geometry.bottom,`the headline runs past the bottom of the screen at ${width}px`).toBeLessThanOrEqual(960+1);
  await page.evaluate(()=>scrollTo(0,0));await page.screenshot({path:`${out}/${lang}-${width}-${reduced?'reduced':'motion'}.png`,animations:'disabled'});
 }
 expect(errors).toEqual([]);
});
