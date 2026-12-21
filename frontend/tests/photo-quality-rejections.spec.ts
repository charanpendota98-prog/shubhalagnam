import {localeHref} from "./locale-href";
import {registerNameField,registerPhoneField,fillGateFields,fillRecoveryEmail} from "./helpers/register-fields";
import {test,expect,type Page} from '@playwright/test';
import fs from 'node:fs';
const cases=JSON.parse(fs.readFileSync('tests/fixtures/photo-quality-errors.json','utf8'));
fs.mkdirSync('artifacts/photo-quality',{recursive:true});
async function fill(page:Page,lang:string){
 await page.goto(localeHref('/register',lang));await page.getByRole('button',{name:/Bride|వధువు/}).click();await page.getByLabel(registerNameField(lang)).fill('Synthetic Capability Test');await page.getByLabel(lang==='en'?'Day':'రోజు',{exact:true}).selectOption('1');await page.getByLabel(lang==='en'?'Month':'నెల',{exact:true}).selectOption('1');await page.getByLabel(lang==='en'?'Year':'సంవత్సరం',{exact:true}).selectOption('1998');await page.locator('#quick-religion').selectOption('Hindu');
 await page.getByRole('button',{name:/Select a caste|Select a community|కులం|సంఘం/}).click();await page.getByRole('button',{name:lang==='en'?'Kapu':'కాపు (Kapu)',exact:true}).click();await page.getByLabel(lang==='en'?'State':'రాష్ట్రం',{exact:true}).selectOption('TS');await page.getByRole('button',{name:/Select a district|జిల్లా ఎంచుకోండి/}).click();await page.getByRole('button',{name:/Hyderabad|హైదరాబాద్/}).click();
 await page.getByLabel(registerPhoneField(lang)).fill('9000000001');await page.getByLabel(lang==='en'?'Password (minimum 8 characters)':'పాస్‌వర్డ్ (కనీసం 8 అక్షరాలు)',{exact:true}).fill('synthetic-test-only');await fillGateFields(page,lang);await fillRecoveryEmail(page);
 await page.getByLabel(lang==='en'?'Choose a photo from your gallery':'గ్యాలరీ నుంచి ఫోటో ఎంచుకోండి',{exact:true}).setInputFiles('tests/fixtures/synthetic-profile.jpg');await page.getByRole('checkbox',{name:/I have permission to upload this photo|ఈ ఫోటోను అప్‌లోడ్ చేయడానికి నాకు అనుమతి ఉంది/}).check();await page.locator('#registration-consent').check();
 
}

for(const lang of ['en','te'])for(const width of [320,390,1280])test(`quality rejection (blur/small/reused/unavailable) retains photo and form ${lang} ${width}`,async({page})=>{
 await page.setViewportSize({width,height:1000});await page.addInitScript(l=>localStorage.setItem('tsap_lang',l),lang);
 let body=cases.FACE_BLURRY,status=422,writes=0,registers=0;await page.route('**/api/**',r=>{const p=new URL(r.request().url()).pathname;if(p==='/api/register'){registers++;return r.fulfill({status,json:body})}if(r.request().method()!=='GET'){writes++;return r.abort()};return r.fulfill({json:p==='/api/auth/capabilities'?{password_login:true,phone_otp:false,passkeys_configured:false}:{success:true,castes:['Kapu'],districts:['Hyderabad'],items:[]}})});
 await fill(page,lang);await expect(page.getByText(lang==='en'?'Selected, not approved.':'ఫోటో ఎంపికైంది; ఇంకా ఆమోదించబడలేదు.',{exact:false})).toBeVisible();const submit=page.getByRole('button',{name:lang==='en'?'Create my profile':'నా ప్రొఫైల్ సృష్టించండి',exact:false});
 for(const reason of ['FACE_BLURRY','FACE_TOO_SMALL','PHOTO_REUSED','FACE_CHECK_UNAVAILABLE']){body=cases[reason];status=reason==='FACE_CHECK_UNAVAILABLE'?503:422;await submit.click();const warning=page.getByText(body.detail[lang],{exact:false});await expect(warning).toBeVisible();await expect(page.getByRole('heading',{name:lang==='en'?'Registration Successful!':'నమోదు విజయవంతంగా పూర్తయింది!',exact:true})).toHaveCount(0);await expect.poll(()=>page.evaluate(()=>!!localStorage.getItem('shubhalagnam_reg_draft_v6')),{timeout:3000}).toBe(true);await expect(page.getByLabel(registerNameField(lang))).toHaveValue('Synthetic Capability Test');const previewImg=page.getByTestId('profile-photo-preview').first();await expect(previewImg).toBeVisible();await expect(previewImg).toHaveAttribute('alt',/\S/);if(reason==='FACE_BLURRY'){await warning.scrollIntoViewIfNeeded();await page.waitForTimeout(500);await page.screenshot({path:`artifacts/photo-quality/${lang}-${width}.png`});}}
 expect(writes).toBe(0);expect(registers).toBe(4);
 // html/body use overflow-x:clip, so scrollWidth never shows overflow. Check real geometry instead.
 const overflowing=await page.evaluate(()=>[...document.querySelectorAll('body *')].filter(e=>{const r=e.getBoundingClientRect();if(!r.width||!r.height)return false;const cs=getComputedStyle(e);if(cs.visibility==='hidden'||cs.display==='none')return false;if(e.closest('[aria-hidden="true"], .mv-ambience'))return false;return r.right>innerWidth+1}).map(e=>e.tagName+'.'+String(e.className).slice(0,40)+' right='+Math.round(e.getBoundingClientRect().right)));
 expect(overflowing).toEqual([]);
});
