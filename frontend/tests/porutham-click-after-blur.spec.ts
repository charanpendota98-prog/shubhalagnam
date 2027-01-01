import {localeHref} from "./locale-href";
import {test,expect} from './fixtures/api-stub-guard';
// Regression: a real pointer click on "Upload for review" right after typing the Profile ID
// must not be swallowed by the blur-triggered status load (button used to disable on blur).
for(const lang of ['en','te'])test(`jathakam upload survives blur status load (${lang})`,async({page})=>{
 await page.setViewportSize({width:1280,height:900});await page.addInitScript(l=>localStorage.setItem('tsap_lang',l),lang);
 const uploads:string[]=[];let statusCalls=0;
 await page.route('**/api/**',async r=>{const u=new URL(r.request().url());const p=u.pathname;
  if(p==='/api/astro/jathakam/upload'&&r.request().method()==='POST'){uploads.push(p);return r.fulfill({json:{success:true,state:'pending_review',message_en:'Queued for review',message_telugu:'రివ్యూ కి పంపబడింది'}});}
  if(p.startsWith('/api/astro/jathakam/')){statusCalls++;await new Promise(x=>setTimeout(x,1500));return r.fulfill({json:{success:true,state:'not_uploaded',tsap_id:'FICTIONAL1'}});}
  return r.fulfill({json:{success:true}});});
 await page.goto(localeHref('/porutham',lang));
 await page.locator('#jathakam-file').setInputFiles({name:'fictional.pdf',mimeType:'application/pdf',buffer:Buffer.from('%PDF-1.4 fictional')});
 const id=page.locator('#jathakam-profile-id');await id.click();await id.fill('FICTIONAL1');
 const btn=page.getByRole('button',{name:lang==='en'?/Upload for review/:/అప్‌లోడ్/});
 await expect(btn).toBeEnabled();
 await btn.scrollIntoViewIfNeeded();
 const box=(await btn.boundingBox())!;
 await page.mouse.move(box.x+box.width/2,box.y+box.height/2);
 await page.mouse.down();
 // blur has run on mousedown; the status load is now in flight
 await expect.poll(()=>statusCalls).toBeGreaterThan(0);
 await page.mouse.up();
 await expect.poll(()=>uploads.length,{timeout:5000}).toBe(1);
});
