import {test,expect} from './fixtures/api-stub-guard';
import {localeHref} from './locale-href';
// When the server cannot run its face check on a REPLACEMENT upload it keeps the member's
// approved photo and answers {success:false, unchanged:true} with bilingual copy. The
// member must be told the photo is still in place - a silent no-op reads as a broken
// upload, which is worse than the 503 this replaced.
//
// FIRST RUN IS THE GATE: this spec has never been executed. It asserts only the surface
// the change added - the data-testid, its role, its text, and the absence of an alert -
// and nothing about layout, ordering or where the line paints, so a shard seeing this
// component for the first time cannot fail it on paint timing. If the gate reds it, the
// fix should be small for the same reason.
const APPROVED_PHOTO='data:image/jpeg;base64,/9j/4AAQSkZJRgABAQEAYABgAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/wAALCAABAAEBAREA/8QAFAABAAAAAAAAAAAAAAAAAAAACf/EABQQAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQEAAD8AKp//2Q==';
const EN='Our photo check could not run just now, so your current photo has been kept. Please try again in a few minutes.';
const TE='ఇప్పుడు మా ఫోటో తనిఖీ అమలు కాలేదు, కాబట్టి మీ ప్రస్తుత ఫోటో అలాగే ఉంది. కొన్ని నిమిషాల తర్వాత మళ్లీ ప్రయత్నించండి.';
for(const lang of ['en','te'])test(`unchanged replacement upload says the photo was kept ${lang}`,async({page})=>{
 await page.setViewportSize({width:1280,height:960});await page.emulateMedia({reducedMotion:'reduce'});let uploads=0;
 await page.addInitScript(l=>{localStorage.setItem('tsap_lang',l);localStorage.setItem('tsap_id','KEPT-PHOTO');localStorage.setItem('tsap_token','fictional-only')},lang);
 await page.route('**/api/**',r=>{const path=new URL(r.request().url()).pathname;
 if(path==='/api/photo/status/KEPT-PHOTO')return r.fulfill({json:{photo_url:APPROVED_PHOTO,photo_status:'approved',photo_reason:'',photo_reason_te:''}});
 if(path==='/api/profile/KEPT-PHOTO')return r.fulfill({json:{success:true,profile:{tsap_id:'KEPT-PHOTO',full_name:'Fictional Kept',gender:'Bride',dob:'1998-01-01',state:'TS',district:'Hyderabad'},completeness_score:96,missing_fields:[]}});
 if(path==='/api/photo/upload'){uploads++;return r.fulfill({json:{success:false,unchanged:true,url:APPROVED_PHOTO,status:'approved',reason:'FACE_CHECK_UNAVAILABLE',message_en:EN,message_telugu:TE}})}
 return r.fulfill({json:{success:true,authenticated:true,valid:true,tsap_id:'KEPT-PHOTO',items:[],profiles:[],total:0}})});
 await page.goto(localeHref('/me',lang));await page.getByRole('button',{name:lang==='en'?/Edit Profile/:/నా ప్రొఫైల్ సవరణ/}).click();await page.locator('#me-full_name').waitFor();
 const section=page.locator('section').filter({has:page.getByRole('button',{name:lang==='en'?'Replace photo':'ఫోటో మార్చండి',exact:true})}).first();
 const chooser=page.waitForEvent('filechooser');await section.getByRole('button',{name:lang==='en'?'Replace photo':'ఫోటో మార్చండి',exact:true}).click();await(await chooser).setFiles('tests/fixtures/synthetic-profile.jpg');
 await expect.poll(()=>uploads).toBe(1);
 // told, in the right language, and NOT shown as an error. Assertions stay on the
 // testid + role surface only: no heading text, no position, no paint timing.
 const note=section.getByTestId('photo-upload-note');
 await expect(note).toHaveAttribute('role','status');
 await expect(note).toHaveText(lang==='en'?EN:TE);
 await expect(section.getByRole('alert')).toHaveCount(0);
});
