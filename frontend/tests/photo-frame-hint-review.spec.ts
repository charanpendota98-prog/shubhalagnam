import {localeHref} from "./locale-href";
import {grantControlSession} from "./fixtures/control-session";
import {test,expect} from '@playwright/test';import fs from 'node:fs';
fs.mkdirSync('artifacts/photo-frame-hint-review',{recursive:true});
// A photo carrying a frame hint is in the review queue BECAUSE a whole-frame or density
// measure flagged it and the face check could not settle it.  The hint reaches the API at
// main.py:12567; without a row on this screen the reviewer sees "blur 152" and no reason
// why this photo is in front of them, which is a check nobody reads.
for(const lang of ['en','te'])test(`the review queue names why a frame-hinted photo is here ${lang}`,async({page})=>{
 await page.setViewportSize({width:390,height:900});
 await page.addInitScript(l=>localStorage.setItem('tsap_lang',l),lang);
 await page.route('**/api/**',async r=>{const u=new URL(r.request().url());
  if(u.pathname==='/api/admin/photos/pending'){return r.fulfill({json:{success:true,count:2,queue:[
   {kind:'photo',revision:'A',tsap_id:'SYNTHETIC_ONLY',name:'Hinted',url:'/api/admin/photos/SYNTHETIC_ONLY/content?kind=photo&revision=A',
    checks:{w:900,h:900,kb:180,blur_score:152.8,soft_frame:true,photo_frame_hint:{reason:'SKIPPED',face_count:0}},at:''},
   {kind:'photo',revision:'B',tsap_id:'SYNTHETIC_TWO',name:'Clean',url:'/api/admin/photos/SYNTHETIC_TWO/content?kind=photo&revision=B',
    checks:{w:900,h:900,kb:420,blur_score:2940.5},at:''}]}})}
  if(u.pathname.endsWith('/content')){return r.fulfill({contentType:'image/png',body:Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAGQAAACMCAIAAAAFl5vsAAABPElEQVR4nO3QQQ3AIADAQMC/jYlABJ5mYX2RJXcKms6zn8E363bAn5gVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZgVmBWYFZbyeIwNDROsPcAAAAABJRU5ErkJggg==','base64')})}
  return r.fulfill({json:{success:true}})});
 await grantControlSession(page);
 await page.goto(localeHref('/admin/photos',lang));
 const hinted=page.getByText(lang==='te'?'ఒకే ముఖం కనిపించలేదు — ఒక వ్యక్తి నిర్ణయించాలి.':'No single face found - a person must decide.',{exact:true});
 await expect(hinted).toBeVisible();
 // The absence case matters as much as the finding: a clean photo must say the check ran
 // and cleared, not leave the reviewer guessing whether the row is missing or negative.
 await expect(page.getByText(lang==='te'?'ఈ ఫోటోకు ఫ్రేమ్ తనిఖీ జరగలేదు.':'Frame check did not run for this photo.',{exact:true})).toBeVisible();
 await expect(page.getByText(lang==='te'?'ఫ్రేమ్ తనిఖీ':'Frame check').first()).toBeVisible();
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBeTruthy();
 await page.screenshot({path:`artifacts/photo-frame-hint-review/${lang}-390.png`,fullPage:true});
});
