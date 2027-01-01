import {localeHref} from "./locale-href";
import {test,expect} from './fixtures/api-stub-guard';import fs from 'node:fs';
/** The hero's motion, as a contract rather than a screenshot: the still paints first and the clip
 * fades in over it only when the visitor allows motion and is not on Save-Data. */
const STUB={json:{success:true,items:[],rows:[],profiles:[],total:0}};
test.beforeEach(async({page})=>{await page.route('**/api/**',r=>r.fulfill(STUB))});
for(const lang of ['en','te'])for(const width of [390,1280])test(`hero clip plays ${lang} ${width}`,async({page})=>{
 await page.setViewportSize({width,height:1000});await page.addInitScript(lang=>localStorage.setItem('tsap_lang',lang),lang);
 const clips:string[]=[];page.on('request',r=>{if(r.url().endsWith('.mp4'))clips.push(r.url())});
 await page.goto(localeHref('/',lang),{waitUntil:'networkidle'});
 const still=page.locator('.hero-bd img.hero-bd__media');
 await expect.poll(()=>still.evaluate(i=>(i as HTMLImageElement).complete&&(i as HTMLImageElement).naturalWidth>0)).toBeTruthy();
 const video=page.locator('.hero-bd video');
 await expect(video).toHaveCount(1);
 const src=await video.getAttribute('src');
 expect(src).toBe(width<768?'/editorial/motion/home-cinema-tall.mp4':'/editorial/motion/home-cinema-wide.mp4');
 expect(clips).toHaveLength(1);
 await expect.poll(()=>video.evaluate(v=>(v as HTMLVideoElement).readyState>=3)).toBeTruthy();
 const before=await video.evaluate(v=>(v as HTMLVideoElement).currentTime);
 await page.waitForTimeout(1200);
 const after=await video.evaluate(v=>(v as HTMLVideoElement).currentTime);
 expect(after).toBeGreaterThan(before);
 expect(await video.evaluate(v=>(v as HTMLVideoElement).paused)).toBe(false);
 expect(await video.evaluate(v=>(v as HTMLVideoElement).muted)).toBe(true);
 // It fades in only once it can play: an opaque poster is not replaced by a black box.
 await expect.poll(()=>video.evaluate(v=>Number(getComputedStyle(v).opacity))).toBeGreaterThan(0.9);
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBeTruthy();
 fs.mkdirSync('artifacts/hero-wedding-motion',{recursive:true});await page.locator('.wedding-editorial').screenshot({path:`artifacts/hero-wedding-motion/${lang}-${width}.png`});
});
for(const mode of ['reduced','save-data'])test(`hero clip stays still on ${mode}`,async({page})=>{
 await page.setViewportSize({width:1280,height:900});
 if(mode==='reduced')await page.emulateMedia({reducedMotion:'reduce'});
 await page.addInitScript(m=>{localStorage.setItem('tsap_lang','en');if(m==='save-data')Object.defineProperty(navigator,'connection',{configurable:true,value:Object.assign(new EventTarget(),{saveData:true,effectiveType:'4g'})})},mode);
 const clips:string[]=[];page.on('request',r=>{if(r.url().endsWith('.mp4'))clips.push(r.url())});
 await page.goto(localeHref('/','en'),{waitUntil:'networkidle'});await page.waitForTimeout(1600);
 await expect(page.locator('.hero-bd video')).toHaveCount(0);
 expect(clips).toEqual([]);
 const still=page.locator('.hero-bd img.hero-bd__media');
 await expect.poll(()=>still.evaluate(i=>(i as HTMLImageElement).complete&&(i as HTMLImageElement).naturalWidth>0)).toBeTruthy();
});
