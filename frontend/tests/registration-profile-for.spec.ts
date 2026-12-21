import {test,expect} from '@playwright/test';
import {localeHref} from "./locale-href";

/**
 * Who is registering decides the stored profile_for value.
 * Self is stored as Self, a son or daughter as Parents, and brother, sister and
 * బంధువు keep the answer the member picks (or empty when they leave it unset).
 * The assertion reads the real multipart body, not the DOM.
 */
const draft={gender:'Bride',full_name:'Fictional Review',religion:'Hindu',dob:'1998-01-01',height:'5 ft 6 in (168 cm)',marital_status:'Pelli Kaledu',caste:'Kapu',education:'B.Tech / B.E.',job:'Software Engineer',work_type:'Software / IT / Tech',salary:'Not applicable',state:'TS',district:'Hyderabad',phone:'9000000001',email:'synthetic.profilefor@example.invalid',family_type:'Nuclear',about_myself:'Fictional about text written for the profile-for draft test, long enough to read as prose.',expectations:'Fictional expectation text written for the profile-for draft test, describing a partner.'};

const cases=[
 {who:'Myself',asked:false,listed:'',want:'Self',registrant:'self'},
 {who:'My son',asked:false,listed:'',want:'Parents',registrant:'son'},
 {who:'My daughter',asked:false,listed:'',want:'Parents',registrant:'daughter'},
 {who:'My brother',asked:true,listed:'Parents',want:'Parents',registrant:'brother'},
 {who:'My sister',asked:true,listed:'',want:'',registrant:'sister'},
 {who:'My relative',asked:true,listed:'Self',want:'Self',registrant:'relative'},
] as const;

for(const c of cases)test(`submitted profile_for follows "${c.who}"`,async({page})=>{
 await page.setViewportSize({width:390,height:1000});
 await page.addInitScript(data=>{localStorage.setItem('tsap_lang','en');localStorage.setItem('shubhalagnam_reg_draft_v6',JSON.stringify({step:4,data}));},draft);
 let raw='';let otherWrites=0;
 await page.route('**/api/**',r=>{
  if(new URL(r.request().url()).pathname==='/api/register'){raw=r.request().postDataBuffer()?.toString()||'';return r.fulfill({status:400,json:{detail:'Isolated submission capture, no account created'}});}
  if(r.request().method()!=='GET')otherWrites++;
  return r.fulfill({json:{success:true,items:[],castes:['Kapu'],districts:['Hyderabad'],password_login:true,phone_otp:false,passkeys_configured:false}});
 });
 await page.goto(localeHref('/register','en'));
 await page.getByRole('button',{name:'Resume',exact:true}).click();
 await page.getByRole('button',{name:c.who,exact:true}).click();
 const listed=page.locator('#profile-listed-by');
 if(c.asked){await expect(listed).toBeVisible();await expect(listed).toHaveValue('');if(c.listed)await listed.selectOption(c.listed);}
 else await expect(listed).toHaveCount(0);
 await page.getByLabel('Password (minimum 8 characters)',{exact:true}).fill('synthetic-test-only');
 await page.getByLabel('Choose a photo from your gallery',{exact:true}).setInputFiles('tests/fixtures/synthetic-profile.jpg');
 await page.getByRole('checkbox',{name:/I have permission to upload this photo/}).check();
 await page.locator('#registration-consent').check();
 await page.getByRole('button',{name:'Create my profile',exact:false}).click();
 await expect.poll(()=>raw.length).toBeGreaterThan(0);
 const value=(key:string)=>raw.split(`name="${key}"\r\n\r\n`)[1]?.split('\r\n')[0];
 expect(value('profile_for')).toBe(c.want);
 // The answer itself travels too: without it a record cannot say how its gender was
 // arrived at, which is how eight bride records with men's names went unexplained.
 expect(value('registrant')).toBe(c.registrant);
 expect(otherWrites).toBe(0);
});
