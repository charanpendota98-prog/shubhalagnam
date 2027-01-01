import {test,expect} from './fixtures/api-stub-guard';
import {localeHref} from './locale-href';
import fs from 'node:fs';
// The uploaded photo's URL used to be /photos/fictional-pending.jpg, which nothing
// serves: /photos/* is proxied to the backend, the backend is not running in the
// visual job, and the page kept re-requesting the image until shard 2 hit its
// 25-minute timeout and produced no report at all. A data URL is a real image
// that is never fetched, so the spec still renders a pending photo and cannot
// hang on a path that does not exist.
const PENDING_PHOTO = 'data:image/jpeg;base64,/9j/4AAQSkZJRgABAQEAYABgAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/wAALCAABAAEBAREA/8QAFAABAAAAAAAAAAAAAAAAAAAACf/EABQQAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQEAAD8AKp//2Q==';
for(const lang of ['en','te'])for(const width of [320,1280])test(`pending photo replacement keeps review/private state ${lang} ${width}`,async({page})=>{
 await page.setViewportSize({width,height:960});await page.emulateMedia({reducedMotion:'reduce'});let uploads=0,fail=false;
 await page.addInitScript(l=>{localStorage.setItem('tsap_lang',l);localStorage.setItem('tsap_id','PENDING-ONLY');localStorage.setItem('tsap_token','fictional-only')},lang);
 await page.route('**/api/**',r=>{const path=new URL(r.request().url()).pathname;
 if(path==='/api/photo/status/PENDING-ONLY')return r.fulfill({json:{photo_url:'',photo_status:'pending',photo_reason:'',photo_reason_te:''}});
 if(path==='/api/profile/PENDING-ONLY')return r.fulfill({json:{success:true,profile:{tsap_id:'PENDING-ONLY',full_name:'Fictional Pending',gender:'Bride',dob:'1998-01-01',state:'TS',district:'Hyderabad'},completeness_score:80,missing_fields:[]}});
 if(path==='/api/photo/upload'){uploads++;return r.fulfill({status:fail?422:200,json:fail?{detail:{message_en:'Fictional upload rejected',message_telugu:'కల్పిత అప్‌లోడ్ తిరస్కరించబడింది'}}:{success:true,url:PENDING_PHOTO,status:'pending'}})}
 return r.fulfill({json:{success:true,authenticated:true,valid:true,tsap_id:'PENDING-ONLY',items:[],profiles:[],total:0}})});
 await page.goto(localeHref('/me',lang));await page.getByRole('button',{name:lang==='en'?/Edit Profile/:/నా ప్రొఫైల్ సవరణ/}).click();await page.locator('#me-full_name').fill('Unsaved Fictional Name');
 // The review card is found by the control it owns, not by a heading and not by being
 // last in the DOM: at some widths the same heading renders twice and .last() picked
 // the copy that is not on screen.
 const section=page.locator('section').filter({has:page.getByTestId('refresh-review-status')}).first();
 const replace=section.getByRole('button',{name:lang==='en'?'Replace photo':'ఫోటో మార్చండి',exact:true});await expect(replace).toBeVisible();await expect(section.getByTestId('refresh-review-status')).toBeVisible();await expect(section).toContainText(lang==='en'?'It stays private until approval.':'అప్రూవల్ వచ్చే వరకు అది ఇతరులకు కనిపించదు.');
 const chooser=page.waitForEvent('filechooser');await replace.click();await(await chooser).setFiles('tests/fixtures/synthetic-profile.jpg');await expect.poll(()=>uploads).toBe(1);await expect(replace).toBeEnabled();await expect(page.locator('#me-full_name')).toHaveValue('Unsaved Fictional Name');await expect(section.getByRole('heading')).toHaveText(lang==='en'?'Photo is waiting for staff review':'ఫోటో సిబ్బంది రివ్యూలో ఉంది');
 fail=true;await section.locator('input[type=file]').setInputFiles('tests/fixtures/synthetic-profile.jpg');await expect.poll(()=>uploads).toBe(2);await expect(section.getByRole('alert')).toContainText(lang==='en'?'Fictional upload rejected':'కల్పిత అప్‌లోడ్ తిరస్కరించబడింది');await expect(replace).toBeEnabled();await expect(page.locator('#me-full_name')).toHaveValue('Unsaved Fictional Name');
 await section.scrollIntoViewIfNeeded();expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBe(true);fs.mkdirSync('artifacts/pending-photo',{recursive:true});await section.screenshot({path:`artifacts/pending-photo/${lang}-${width}.png`});
});
