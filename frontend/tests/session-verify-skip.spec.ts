import {localeHref} from "./locale-href";
import {test,expect,type Route} from '@playwright/test';
// L9: anonymous visitors must not pay a /api/auth/verify round trip; any sign of a session still must.
async function visit(page:any,setup:(ctx:any)=>Promise<void>|void,init?:()=>void){
 let verifies=0;
 await setup(page.context());
 if(init)await page.addInitScript(init);
 await page.route('**/api/**',(r:Route)=>{const p=new URL(r.request().url()).pathname;
  if(p==='/api/auth/verify'){verifies++;return r.fulfill({status:200,json:{valid:true,tsap_id:'COOKIE_OWNER'}})}
  return r.fulfill({json:{success:true,items:[],profiles:[],rows:[],total:0,searches:[],saved:[]}})});
 await page.goto(localeHref('/matches?district=Hyderabad','en'));
 await page.waitForLoadState('networkidle');
 await page.getByRole('heading').first().waitFor();
 await page.waitForTimeout(2500); // hydration and effects settle before counting
 return ()=>verifies;
}
test('anonymous visitor makes no auth verify call',async({page})=>{
 const v=await visit(page,()=>{});
 expect(v()).toBe(0);
});
test('member CSRF cookie alone still verifies',async({page,baseURL})=>{
 const v=await visit(page,async ctx=>{await ctx.addCookies([{name:'mv_member_csrf',value:'x',url:baseURL||'http://127.0.0.1:3000'}])});
 await expect.poll(()=>v()).toBeGreaterThan(0);
});
test('stored profile-id hint alone still verifies',async({page})=>{
 const v=await visit(page,()=>{},()=>{localStorage.setItem('tsap_id','HINT')});
 await expect.poll(()=>v()).toBeGreaterThan(0);
});
