import {localeHref} from "./locale-href";
import {registerNameField,registerPhoneField,fillGateFields} from "./helpers/register-fields";
import {test,expect,type Page} from '@playwright/test';
import fs from 'node:fs';
fs.mkdirSync('artifacts/registration-result-portability',{recursive:true});
async function fill(page:Page,lang:string){
 await page.goto(localeHref('/register',lang));await page.getByRole('button',{name:/Bride|వధువు/}).click();await page.getByLabel(registerNameField(lang)).fill('Synthetic Capability Test');await page.getByLabel(lang==='en'?'Day':'రోజు',{exact:true}).selectOption('1');await page.getByLabel(lang==='en'?'Month':'నెల',{exact:true}).selectOption('1');await page.getByLabel(lang==='en'?'Year':'సంవత్సరం',{exact:true}).selectOption('1998');await page.locator('#quick-religion').selectOption('Hindu');
 await page.getByRole('button',{name:/Select a caste|Select a community|కులం|సంఘం/}).click();await page.getByRole('button',{name:lang==='en'?'Kapu':'కాపు (Kapu)',exact:true}).click();await page.getByLabel(lang==='en'?'State':'రాష్ట్రం',{exact:true}).selectOption('TS');await page.getByRole('button',{name:/Select a district|జిల్లా ఎంచుకోండి/}).click();await page.getByRole('button',{name:/Hyderabad|హైదరాబాద్/}).click();
 await page.getByLabel(registerPhoneField(lang)).fill('9000000001');await page.getByLabel(lang==='en'?'Password (minimum 8 characters)':'పాస్‌వర్డ్ (కనీసం 8 అక్షరాలు)',{exact:true}).fill('synthetic-test-only');await fillGateFields(page,lang);
 await page.getByLabel(lang==='en'?'Choose a photo from your gallery':'గ్యాలరీ నుంచి ఫోటో ఎంచుకోండి',{exact:true}).setInputFiles('tests/fixtures/synthetic-profile.jpg');await page.getByRole('checkbox',{name:/I have permission to upload this photo|ఈ ఫోటోను అప్‌లోడ్ చేయడానికి నాకు అనుమతి ఉంది/}).check();await page.locator('#registration-consent').check();
 
}

// The review block the server actually sends. Without it the screen cannot confirm a
// submission and falls to the honest branch, so a fixture that omits it is a draft, not
// a pending review - the nine cases below set it explicitly for that reason.
const REVIEW_SUBMITTED={state:'submitted',missing:[],missing_count:0,core_total:8};
// The phone chip has TWO conditions and both must be covered: result.phone_verified decides
// WHICH label, the phone_otp capability decides WHETHER the unverified label may appear at
// all. The nine original cases are today's deployment (OTP off, unverified), so they pin the
// absent branch. The two added pairs pin the branches this deployment cannot show - an
// unverified member on an OTP-on deployment, and a verified member on an OTP-off one - so the
// suite does not go quiet on the day OTP is switched on, which is the day nobody is watching
// this screen.
const RESULT_CASES=[
 ...['en','te'].flatMap(lang=>[320,390,1280].map(width=>({lang,width,photoStatus:'pending',phoneOtp:false,phoneVerified:false}))),
 ...['approved','rejected','none'].map(photoStatus=>({lang:'te',width:390,photoStatus,phoneOtp:false,phoneVerified:false})),
 ...['en','te'].map(lang=>({lang,width:390,photoStatus:'pending',phoneOtp:true,phoneVerified:false})),
 ...['en','te'].map(lang=>({lang,width:390,photoStatus:'pending',phoneOtp:false,phoneVerified:true})),
];
for(const {lang,width,photoStatus,phoneOtp,phoneVerified} of RESULT_CASES)test(`portable registration result ${lang} ${width} ${photoStatus} otp=${phoneOtp} verified=${phoneVerified}`,async({page})=>{
 await page.setViewportSize({width,height:900});await page.addInitScript(l=>localStorage.setItem('tsap_lang',l),lang);const writes:string[]=[];
 await page.route('**/api/**',r=>{const p=new URL(r.request().url()).pathname;if(r.request().method()!=='GET')writes.push(p);
 if(p==='/api/register')return r.fulfill({status:201,json:{success:true,tsap_id:'FICTIONAL-RESULT',card_url:'',credits:4,phone_verified:phoneVerified,phone_otp:phoneOtp,is_approved:false,review:REVIEW_SUBMITTED,email_verify:{required:true,verified:false,sent:true},referral:{my_code:'FIXTURE',joined_with:{ok:true,bonus_credits:1}}}});
 if(p==='/api/photo/status/FICTIONAL-RESULT')return r.fulfill({json:{photo_url:'',photo_status:photoStatus,photo_reason:'',photo_reason_te:''}});
 // DELIBERATELY THE OPPOSITE of the case: the register response now carries the capability,
    // and the chip must read THAT. A green case here therefore proves the response key won, not
    // that two sources happened to agree.
    if(p==='/api/auth/capabilities')return r.fulfill({json:{password_login:true,login_identifier:'phone',phone_otp:!phoneOtp,email_recovery_configured:true,passkeys_configured:true,email_optional_at_registration:true}});
 return r.fulfill({json:{success:true,castes:['Kapu'],districts:['Hyderabad'],items:[]}});
 });
 await fill(page,lang);await page.getByRole('button',{name:lang==='en'?'Create my profile':'నా ప్రొఫైల్ సృష్టించండి',exact:false}).click();await expect(page.getByRole('heading',{name:lang==='en'?'Registration Successful!':'నమోదు విజయవంతంగా పూర్తయింది!',exact:true})).toBeVisible();
 await expect(page.getByRole('heading',{name:photoStatus==='pending'?(lang==='en'?'Photo is waiting for staff review':'ఫోటో సిబ్బంది రివ్యూలో ఉంది'):photoStatus==='approved'?'ఫోటో రివ్యూ పూర్తయింది':photoStatus==='rejected'?'మరో ఫోటో అవసరం':'ప్రొఫైల్ ఫోటో యాడ్ చేయండి',exact:true})).toBeVisible();
 const root=page.locator('.mv-register-workspace');const text=await root.innerText();expect(/\p{Extended_Pictographic}/u.test(text)).toBe(false);
 if(lang==='te'){for(const fragment of ['interest-request','cash','contact unlock','referrer','reward','Valid referral','Partner Preferences','My Profile','suitability','identity verification','privacy'])expect(text).not.toContain(fragment);expect(text).not.toMatch(/S_(99|199|299|499)\b/);for(const fact of ['+2','+1','₹50','₹99','వ్యక్తిగత ప్లాన్','మినహాయింపులు','సిబ్బంది రివ్యూ చేసి','హామీ లేదు'])expect(text).toContain(fact);}if(lang==='te'&&photoStatus==='pending')expect(text).toContain('వ్యక్తి ఐడీను వెరిఫై చేయదు');if(lang==='te'&&photoStatus==='approved')expect(text).toContain('ఇది వ్యక్తి ఐడీను లేదా ప్రొఫైల్‌లోని ఇతర వివరాలను వెరిఫై చేయదు');if(lang==='te')expect(text).toContain(photoStatus==='pending'?'వ్యక్తి ఐడీను వెరిఫై చేయదు':photoStatus==='approved'?'ఇతర వివరాలను వెరిఫై చేయదు':photoStatus==='rejected'?'ఒక్కరే కనిపించే':'గోప్యత ఎంపిక');expect(await root.locator('svg').count()).toBeGreaterThan(8);
 await expect(page.getByLabel(lang==='en'?'Your password':'మీ పాస్‌వర్డ్',{exact:true})).toBeVisible();await expect(page.getByRole('button',{name:lang==='en'?'Register Passkey':'పాస్‌కీ సెటప్ చేయండి',exact:true})).toBeDisabled();
 await expect(root).toContainText(lang==='en'?'4 interest requests':'4 పరిచయ రిక్వెస్ట్‌లు');await expect(root).toContainText(lang==='en'?'Review pending':'రివ్యూ కోసం వేచి ఉంది');const verifiedChip=lang==='en'?'Phone OTP verified':'ఫోన్ OTP వెరిఫై అయింది';
 const unverifiedChip=lang==='en'?'Phone not OTP verified':'ఫోన్ OTP వెరిఫై కాలేదు';
 // verified is never suppressed, whatever the capability says: it is a true fact about the member.
 if(phoneVerified){await expect(root).toContainText(verifiedChip);await expect(root).not.toContainText(unverifiedChip);}
 // unverified is shown only where it can be acted on, i.e. where phone OTP is actually available.
 else if(phoneOtp){await expect(root).toContainText(unverifiedChip);await expect(root).not.toContainText(verifiedChip);}
 // and on today's deployment it is absent, because there is nothing the member could do about it.
 else{await expect(root).not.toContainText(unverifiedChip);await expect(root).not.toContainText(verifiedChip);}
 for(const path of ['/me','/matches','/referral','/biodata'])expect(await root.locator(`a[href="${localeHref(path,lang)}"]`).count()).toBeGreaterThan(0);
 expect(writes).toEqual(['/api/register']);expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBeTruthy();await page.locator('h1').click();await page.evaluate(()=>window.scrollTo(0,0));await root.screenshot({path:`artifacts/registration-result-portability/result-${lang}-${width}-${photoStatus}-otp${phoneOtp?'1':'0'}-verified${phoneVerified?'1':'0'}.png`});
});

// The branch that exists today: a response with no review block cannot confirm a
// submission, so the screen says so. Do NOT "simplify" the mock by dropping the review
// key from the cases above - doing that is what made nine green assertions sit on top of
// an untested branch, and it would put the old lie back on the strength of a missing field.
test('registration result with no review block says it was not submitted',async({page})=>{
 await page.setViewportSize({width:390,height:900});await page.addInitScript(l=>localStorage.setItem('tsap_lang',l),'en');
 await page.route('**/api/**',r=>{const p=new URL(r.request().url()).pathname;
 if(p==='/api/register')return r.fulfill({status:201,json:{success:true,tsap_id:'FICTIONAL-RESULT',card_url:'',credits:4,phone_verified:false,is_approved:false,email_verify:{required:true,verified:false,sent:true},referral:{my_code:'FIXTURE',joined_with:{ok:true,bonus_credits:1}}}});
 if(p==='/api/photo/status/FICTIONAL-RESULT')return r.fulfill({json:{photo_url:'',photo_status:'pending',photo_reason:'',photo_reason_te:''}});
 if(p==='/api/auth/capabilities')return r.fulfill({json:{password_login:true,login_identifier:'phone',phone_otp:false,email_recovery_configured:true,passkeys_configured:true,email_optional_at_registration:true}});
 return r.fulfill({json:{success:true,castes:['Kapu'],districts:['Hyderabad'],items:[]}});});
 await fill(page,'en');await page.getByRole('button',{name:'Create my profile',exact:false}).click();
 const root=page.locator('.mv-register-workspace');
 await expect(root).toContainText('Saved — not submitted for review yet');
 await expect(root).toContainText('Not submitted yet');
 await expect(root).not.toContainText('Review pending');
 await expect(root).not.toContainText('Submitted for review');
});

// A draft that names a missing field must show the completion step instead of the
// success screen. This is the only place the step's gate is exercised end to end.
test('registration result with missing fields shows the completion step',async({page})=>{
 await page.setViewportSize({width:390,height:900});await page.addInitScript(l=>localStorage.setItem('tsap_lang',l),'en');
 await page.route('**/api/**',r=>{const p=new URL(r.request().url()).pathname;
 if(p==='/api/register')return r.fulfill({status:201,json:{success:true,tsap_id:'FICTIONAL-RESULT',card_url:'',credits:4,phone_verified:false,is_approved:false,review:{state:'draft',missing:[{key:'family_type',en:'Family type',te:'కుటుంబ రకం'}],missing_count:1,core_total:8},email_verify:{required:true,verified:false,sent:true},referral:{my_code:'FIXTURE',joined_with:{ok:true,bonus_credits:1}}}});
 if(p==='/api/photo/status/FICTIONAL-RESULT')return r.fulfill({json:{photo_url:'',photo_status:'pending',photo_reason:'',photo_reason_te:''}});
 if(p==='/api/auth/capabilities')return r.fulfill({json:{password_login:true,login_identifier:'phone',phone_otp:false,email_recovery_configured:true,passkeys_configured:true,email_optional_at_registration:true}});
 return r.fulfill({json:{success:true,castes:['Kapu'],districts:['Hyderabad'],items:[]}});});
 await fill(page,'en');await page.getByRole('button',{name:'Create my profile',exact:false}).click();
 await expect(page.getByRole('heading',{name:'Your profile is saved. A few details are still needed.',exact:true})).toBeVisible();
 await expect(page.getByRole('heading',{name:'Registration Successful!',exact:true})).toHaveCount(0);
 await expect(page.getByLabel('Family type')).toBeVisible();
});
