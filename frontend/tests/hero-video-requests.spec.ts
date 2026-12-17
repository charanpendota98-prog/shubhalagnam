import {localeHref} from "./locale-href";
import {test,expect} from '@playwright/test';
for(const mode of ['normal','reduced','savedata','slow3g'])test(`video requests ${mode}`,async({page})=>{
 if(mode==='reduced')await page.emulateMedia({reducedMotion:'reduce'});
 if(mode==='savedata')await page.addInitScript(()=>Object.defineProperty(navigator,'connection',{value:{saveData:true,effectiveType:'4g'},configurable:true}));
 if(mode==='slow3g')await page.addInitScript(()=>Object.defineProperty(navigator,'connection',{value:{saveData:false,effectiveType:'3g'},configurable:true}));
 const reqs:string[]=[];page.on('request',r=>{if(/\/editorial\/motion\/.*\.mp4/.test(r.url()))reqs.push(r.url())});
 await page.setViewportSize({width:1280,height:900});await page.addInitScript(()=>localStorage.setItem('tsap_lang','en'));
 await page.goto(localeHref('/','en'));await page.waitForTimeout(2500);
 const vids=await page.locator('.hero-bd video').count();
 const playing=vids?await page.locator('.hero-bd video').first().evaluate(v=>new Promise(res=>{const a=(v as HTMLVideoElement).currentTime;setTimeout(()=>res((v as HTMLVideoElement).currentTime>a||!(v as HTMLVideoElement).paused),1200)})):false;
 const poster=await page.locator('.hero-bd img.hero-bd__media').count();
 if(mode==='normal'){expect(reqs.length).toBeGreaterThan(0);expect(vids).toBeGreaterThan(0);}else{expect(reqs.length).toBe(0);expect(vids).toBe(0);expect(poster).toBeGreaterThan(0);}
});
