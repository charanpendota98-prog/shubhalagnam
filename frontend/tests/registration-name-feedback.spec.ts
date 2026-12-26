import {localeHref} from "./locale-href";
import {registerNameField} from "./helpers/register-fields";
import {test,expect} from '@playwright/test';
import fs from 'node:fs';
import {registrationNameError,registrationFailureMessage} from '../src/lib/registration-validation';
import {apiDisplayMessage} from '../src/lib/api';
fs.mkdirSync('artifacts/registration-name',{recursive:true});
for(const value of ['', 'A', 'Member123', 'Name@', 'A'.repeat(61), '<b>Test</b>', 'Name\nOther'])test(`name rejects ${JSON.stringify(value)}`,()=>{expect(registrationNameError(value,false)).toContain('Full name:');expect(registrationNameError(value,true)).toContain('పూర్తి పేరు:')});
for(const value of ['Cherry Pendota','పెండోట చెర్రీ',"O'Neil",'A-B','A. B.','A'.repeat(60),'  Valid Name  '])test(`name accepts ${value}`,()=>expect(registrationNameError(value,false)).toBe(''));
test('legacy name rejection is actionable instead of generic',()=>{const p={detail:'⚠️ Name లో letters మాత్రమే (2-60 chars)'};expect(apiDisplayMessage(p,false,'Generic')).toBe('Generic');expect(registrationFailureMessage(p,false)).toContain('Full name:');expect(registrationFailureMessage(p,true)).toContain('పూర్తి పేరు:');expect(registrationFailureMessage({detail:'A different error'},false)).toBe('A different error')});
for(const lang of ['en','te'])for(const width of [320,390,1280])test(`full final step returns to name without upload ${lang} ${width}`,async({page})=>{
 await page.setViewportSize({width,height:1000});await page.addInitScript(l=>{localStorage.setItem('tsap_lang',l);localStorage.setItem('shubhalagnam_reg_draft_v6',JSON.stringify({step:5,data:{full_name:'Fictional123',gender:'Groom',dob:'1995-05-12',height:'5 ft 6 in (168 cm)',marital_status:'Pelli Kaledu',religion:'Hindu',caste:'Kapu',work_type:'Software / IT / Tech',education:'B.Tech / B.E.',job:'Software Engineer',salary:'Not applicable',state:'TS',district:'Hyderabad',phone:'9000000001'}}))},lang);
 let writes=0;await page.route('**/api/**',r=>{if(r.request().method()!=='GET'){writes++;return r.abort()};return r.fulfill({json:{success:true,items:[],castes:['Kapu'],districts:['Hyderabad']}})});
 await page.goto(localeHref('/register',lang));await page.getByRole('button',{name:lang==='en'?'Resume':'కొనసాగించండి',exact:true}).click();await page.getByRole('button',{name:lang==='en'?'5-step full registration':'5-దశల పూర్తి నమోదు',exact:true}).click();await page.getByTestId('register-submit').click();
 /* TWO ELEMENTS CARRY THIS MESSAGE AND BOTH ARE DELIBERATE: a summary list above the form, which a
   screen-reader user can navigate as a list, and the inline paragraph beside the field, which is
   what a sighted member is looking at. A text locator cannot tell them apart, so this asserts the
   inline one by id - the element the assertion is really about - and the next line pins the summary
   so the a11y addition cannot be deleted without a red. */
 const error=page.locator('[id$="-error"]').filter({hasText:registrationNameError('Fictional123',lang==='te')}).first();await expect(error).toBeVisible();
 await expect(page.getByRole('alert').filter({hasText:registrationNameError('Fictional123',lang==='te')})).toContainText(registrationNameError('Fictional123',lang==='te'));await expect(page.getByLabel(registerNameField(lang))).toBeVisible();expect(writes).toBe(0);expect(await page.evaluate(()=>!!localStorage.getItem('shubhalagnam_reg_draft_v6'))).toBe(true);expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBe(true);await error.scrollIntoViewIfNeeded();await page.waitForTimeout(700);await page.screenshot({path:`artifacts/registration-name/name-${lang}-${width}.png`});
});
