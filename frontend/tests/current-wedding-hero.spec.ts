import {localeHref} from "./locale-href";
import {test,expect} from '@playwright/test';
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
  // request and then assert an empty array that could never be empty.
  const clips:string[]=[];page.on('request',r=>{if(r.url().endsWith('.mp4'))clips.push(r.url())});
  await page.emulateMedia({reducedMotion:reduced?'reduce':'no-preference'});await page.goto(localeHref('/',lang));
  const hero=page.locator('.wedding-editorial'),title=hero.locator('h1');await expect(hero).toHaveCount(1);await expect(title).toHaveCount(1);await expect(title).toHaveText(lang==='en'?'Two hearts.One beautiful beginning.':'రెండు మనసులు.ఒక అందమైన ఆరంభం.');await expect(title).toBeVisible();await page.evaluate(()=>document.fonts.ready);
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
  await page.evaluate(()=>scrollTo(0,0));await page.screenshot({path:`${out}/${lang}-${width}-${reduced?'reduced':'motion'}.png`,animations:'disabled'});
 }
 expect(errors).toEqual([]);
});
