import {localeHref} from "./locale-href";
import {test,expect} from '@playwright/test';import fs from 'node:fs';

/**
 * A person who cannot log in can raise a complaint and gets a reference.
 *
 * The route exists because every other support surface needs a session, and the
 * site publishes a 24-hour acknowledgement. The assertion that matters here is the
 * last one: the screen shows the reference the server issued, not a bare "sent".
 */
for(const lang of ['en','te'])for(const width of [320,390,1280])test(`public complaint form ${lang} ${width}`,async({page})=>{
  fs.mkdirSync('artifacts/public-complaint',{recursive:true});
  await page.setViewportSize({width,height:900});
  await page.addInitScript(l=>{localStorage.setItem('tsap_lang',l)},lang);
  let state:'fail'|'ok'='fail';
  const errors:string[]=[];page.on('pageerror',e=>errors.push(String(e)));
  const posted:string[]=[];
  await page.route('**/api/**',r=>{
    const url=new URL(r.request().url());
    if(url.pathname==='/api/complaints'&&r.request().method()==='POST'){
      posted.push(r.request().postData()||'');
      if(state==='fail')return r.fulfill({status:503,json:{success:false,detail:{en:'Your complaint could not be saved. Please try again.',te:'మీ ఫిర్యాదు సేవ్ కాలేదు. మళ్లీ ప్రయత్నించండి.'}}});
      return r.fulfill({json:{success:true,reference:'CMP-261222-AB12CD',duplicate:false,contact_reachable:true,acknowledge_by:'2026-12-23T16:00:00',message:{en:'Your complaint is recorded. Reference CMP-261222-AB12CD.',te:'మీ ఫిర్యాదు నమోదైంది. Reference CMP-261222-AB12CD.'}}});
    }
    return r.fulfill({json:{success:true,enabled:false,items:[],tickets:[]}});
  });
  await page.goto(localeHref('/complaint',lang));
  const subject=page.getByLabel(lang==='en'?'Subject':'విషయం',{exact:true});
  await subject.fill('Cannot log in');
  await page.getByLabel(lang==='en'?'What happened?':'ఏం జరిగింది?',{exact:true}).fill('My account says it is blocked and I cannot sign in to ask why.');
  await page.getByLabel(lang==='en'?'Phone or email so we can reply':'మేము reply ఇవ్వడానికి phone లేదా email',{exact:true}).fill('person@example.com');
  const send=page.getByRole('button',{name:lang==='en'?'Send complaint':'ఫిర్యాదు పంపండి',exact:true});
  await send.click();
  // A refused save says so, and keeps what the person typed.
  await expect(page.getByRole('alert')).toContainText(lang==='en'?'could not be saved':'సేవ్ కాలేదు');
  await expect(subject).toHaveValue('Cannot log in');
  state='ok';
  await send.click();
  // The reference is on the screen, and it is the one the server issued.
  await expect(page.getByRole('heading',{name:'CMP-261222-AB12CD',exact:true})).toBeVisible();
  await expect(page.getByText(lang==='en'?'Keep this reference number. It is how we find your complaint.':'ఈ reference number ను భద్రంగా ఉంచుకోండి. దానితోనే మేము మీ ఫిర్యాదును కనుగొంటాం.',{exact:true})).toBeVisible();
  expect(posted.length).toBe(2);
  expect(JSON.parse(posted[1]).contact).toBe('person@example.com');
  expect(errors).toEqual([]);
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBeTruthy();
  await page.screenshot({path:`artifacts/public-complaint/${lang}-${width}.png`});
});
