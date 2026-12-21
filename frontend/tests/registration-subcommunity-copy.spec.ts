import {localeHref} from "./locale-href";
import {test,expect} from '@playwright/test';

// The sub-community field only renders on step 2 of the full registration form,
// and its label and hint come from strings that are looked up in the English
// copy map. Nothing else in the suite asserts them, so a broken lookup shows up
// as a blank hint rather than a failure.
//
// WHY THESE STRINGS ARE PINNED, AND WHAT TO DO WHEN ONE FAILS
// This spec sat in scripts/gate-parity.json as "not yet run", so nothing executed
// it and it rotted: two Telugu strings were rewritten on the page and the spec kept
// asserting the old wording. The page was right in both cases - the served bytes
// (release c09450a) carry the Telugu label and both hints - so the expectations
// were corrected to the served copy rather than the page being changed to match.
// A failure here now means one of two things, and the message should say which:
// the copy moved again (update the string from the page, as this commit did), or
// the Telugu fell back to English / went blank (fix the page).
const DRAFT={step:1,data:{full_name:'Test Member',gender:'Groom',dob:'1995-05-12',height:'5 ft 6 in (168 cm)',marital_status:'Pelli Kaledu',religion:'Muslim',caste:'Other / self-described',caste_custom:'Other / self-described',work_type:'Software / IT / Tech',education:'B.Tech / B.E.',job:'Engineer',salary:'Not applicable',state:'TS',district:'Hyderabad',phone:'9000000001'}};

for(const lang of ['en','te'] as const)for(const width of [390,1280])test(`sub-community copy ${lang} ${width}`,async({page})=>{
 await page.setViewportSize({width,height:1200});
 await page.addInitScript(([l,d])=>{localStorage.setItem('tsap_lang',l);localStorage.setItem('shubhalagnam_reg_draft_v6',JSON.stringify(d))},[lang,DRAFT] as const);
 await page.route('**/api/**',r=>{
   if(r.request().method()!=='GET')return r.abort();
   return r.fulfill({json:{success:true,items:[],castes:['Other / self-described'],districts:['Hyderabad']}});
 });
 await page.goto(localeHref('/register',lang));
 await page.getByRole('button',{name:lang==='en'?'Resume':'కొనసాగించండి',exact:true}).click();
 const full=page.getByRole('button',{name:lang==='en'?/full registration/i:/పూర్తి నమోదు/});
 await expect(full).toBeVisible({timeout:20000});
 await full.first().click();
 const next=page.getByRole('button',{name:lang==='en'?/Next →/:/ముందుకు/});
 await expect(next).toBeVisible({timeout:20000});
 await next.first().click();
 const label=lang==='en'?'Sub-community':'ఉపసమాజం (Sub-community)';
 const hint=lang==='en'
   ?'No list is available for this detail. You can enter your own description.'
   :'ఈ వివరానికి సిద్ధంగా ఉన్న జాబితా లేదు; మీరు స్వయంగా నమోదు చేయవచ్చు.';
 await expect(page.getByText(label,{exact:false}).first()).toBeVisible({timeout:15000});
 await expect(page.getByText(hint,{exact:false}).first()).toBeVisible({timeout:15000});
 if(lang==='te')expect(await page.locator('body').innerText()).not.toMatch(/\(optional\)/);
});

// Same class of risk on a different field: the email hint is picked by a locale
// branch, not by the copy map, so a wrong branch would show the Telugu hint in
// English mode and nothing would fail. The pin names the CURRENT promise - the field is
// required because it is the only recovery channel - so a copy change has to be made
// here deliberately rather than sliding through.
for(const lang of ['en','te'] as const)test(`email recovery hint ${lang}`,async({page})=>{
 await page.setViewportSize({width:390,height:1200});
 await page.addInitScript((l)=>localStorage.setItem('tsap_lang',l),lang);
 await page.route('**/api/**',r=>{
   if(r.request().method()!=='GET')return r.abort();
   return r.fulfill({json:{success:true,items:[],castes:[],districts:['Hyderabad']}});
 });
 await page.goto(localeHref('/register',lang));
 const hint=lang==='en'
   ?'We need this so you can get back in if you forget your password. Recovery goes to a verified address.'
   :'పాస్‌వర్డ్ మర్చిపోతే తిరిగి లోపలికి రావడానికి ఇది కావాలి. వెరిఫై చేసిన ఈమెయిల్‌కే రికవరీ లింక్ వెళ్తుంది.';
 await expect(page.getByText(hint,{exact:false}).first()).toBeVisible({timeout:20000});
});
