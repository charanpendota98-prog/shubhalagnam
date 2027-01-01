import {localeHref} from "./locale-href";
import {test,expect} from './fixtures/api-stub-guard';

for(const lang of ['en','te'])for(const width of [390,1440])test(`visible password login form submits a confirmed session ${lang} ${width}`,async({page})=>{
 await page.setViewportSize({width,height:width===390?844:900});
 await page.addInitScript(l=>localStorage.setItem('tsap_lang',l),lang);
 await page.route('**/api/**',r=>{
  const path=new URL(r.request().url()).pathname;
  if(path==='/api/auth/capabilities')return r.fulfill({json:{password_login:true,phone_otp:false,email_recovery_configured:true,passkeys_configured:false}});
  if(path==='/api/auth/login-password')return r.fulfill({headers:{'set-cookie':'mv_member_session=fictional-session; Path=/; HttpOnly; SameSite=Lax'},json:{success:true,tsap_id:'FICTIONAL-TEST',auth_token:''}});
  if(path==='/api/auth/verify')return r.fulfill({json:{valid:true,tsap_id:'FICTIONAL-TEST'}});
  return r.fulfill({status:503,json:{detail:'Isolated fixture'}});
 });
 await page.goto(localeHref('/login',lang));
 const root=page.locator('.mv-login-workspace');
 const form=root.locator('form');
 await expect(form).toHaveCount(1);
 const submit=form.locator('button[type="submit"]');
 await expect(submit).toBeVisible();
 await expect(submit).toHaveText(lang==='en'?'Login':'లాగిన్ అవ్వండి');
 if(width===390){
  await expect(page.locator('.mobile-bottom-nav')).toHaveCount(0);
  const bounds=await submit.boundingBox();
  if(!bounds)throw new Error('The login submit button has no visible geometry.');
  expect(bounds.y).toBeLessThan(844);
  expect(bounds.y+bounds.height).toBeLessThan(844);
  const hit=await submit.evaluate((el,point)=>document.elementFromPoint(point.x,point.y)===el,{x:bounds.x+bounds.width/2,y:bounds.y+bounds.height/2});
  expect(hit).toBe(true);
 }
 await page.screenshot({path:`artifacts/login-submit/visible-password-${lang}-${width}.png`});
 await root.locator('#login-phone').fill('9876501234');
 await root.locator('#login-pw').fill('fictional-only');
 await submit.click();
 await expect(page).toHaveURL(/\/requests/);
 await expect.poll(()=>page.evaluate(()=>localStorage.getItem('tsap_id'))).toBe('FICTIONAL-TEST');
 expect((await page.context().cookies()).some(c=>c.name==='mv_member_session'&&c.httpOnly)).toBe(true);
});

// Production currently reports phone_otp:false. This mocked-capability case keeps the dormant OTP form path covered.
for(const lang of ['en','te'])test(`OTP mode submits only OTP fields ${lang}`,async({page})=>{
 await page.setViewportSize({width:390,height:900});
 await page.addInitScript(l=>localStorage.setItem('tsap_lang',l),lang);
 const posts:{path:string;body:unknown}[]=[];
 await page.route('**/api/**',r=>{
  const path=new URL(r.request().url()).pathname;
  if(path==='/api/auth/capabilities')return r.fulfill({json:{password_login:true,phone_otp:true,email_recovery_configured:true,passkeys_configured:false}});
  if(path==='/api/otp/send'){posts.push({path,body:r.request().postDataJSON()});return r.fulfill({json:{success:true}});}
  if(path==='/api/otp/verify'){
   posts.push({path,body:r.request().postDataJSON()});
   return r.fulfill({headers:{'set-cookie':'mv_member_session=fictional-otp-session; Path=/; HttpOnly; SameSite=Lax'},json:{success:true,phone_verified:true,has_account:true,tsap_id:'FICTIONAL-OTP',auth_token:''}});
  }
  if(path==='/api/auth/verify')return r.fulfill({json:{valid:true,tsap_id:'FICTIONAL-OTP'}});
  return r.fulfill({status:503,json:{detail:'Isolated fixture'}});
 });
 await page.goto(localeHref('/login',lang));
 const root=page.locator('.mv-login-workspace');
 await root.locator('#login-phone').fill('9876501234');
 await root.locator('#login-pw').fill('stale-password-must-not-submit');
 await root.getByRole('button',{name:lang==='en'?'Mobile OTP':'OTP లాగిన్',exact:true}).click();
 const form=root.locator('form');
 const send=form.locator('button[type="submit"]');
 await expect(send).toHaveText(lang==='en'?'Send OTP Code':'OTP కోడ్ పంపు');
 await page.screenshot({path:`artifacts/login-submit/visible-otp-${lang}-390.png`});
 await send.click();
 await expect(root.locator('#login-otp')).toBeVisible();
 await root.locator('#login-otp').fill('1234');
 await root.locator('#login-otp').press('Enter');
 await expect(page).toHaveURL(/\/requests/);
 await expect.poll(()=>page.evaluate(()=>localStorage.getItem('tsap_id'))).toBe('FICTIONAL-OTP');
 expect((await page.context().cookies()).some(c=>c.name==='mv_member_session'&&c.httpOnly)).toBe(true);
 expect(posts).toEqual([
  {path:'/api/otp/send',body:{phone:'9876501234'}},
  {path:'/api/otp/verify',body:{phone:'9876501234',code:'1234'}},
 ]);
});
