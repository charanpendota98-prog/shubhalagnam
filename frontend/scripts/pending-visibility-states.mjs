import { chromium } from 'playwright';
const base=process.argv[2];
const ID='TSAPTEST01';
const b=await chromium.launch();
async function run(label, profile, expect){
  const ctx=await b.newContext({viewport:{width:1280,height:900}});
  await ctx.addInitScript((id)=>{try{localStorage.setItem('tsap_id',id);}catch(e){}},ID);
  const page=await ctx.newPage();
  await page.route('**/api/auth/verify**',r=>r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({valid:true,tsap_id:ID})}));
  await page.route('**/api/profile/**',r=>{
    if(/\/restore$/.test(r.request().url())) return r.fulfill({status:200,contentType:'application/json',body:'{"success":true,"profile_visibility":"visible"}'});
    return r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({success:true,profile})});
  });
  await page.goto(base+'/me',{waitUntil:'networkidle',timeout:60000}).catch(()=>{});
  await page.waitForTimeout(2500);
  const i=await page.evaluate(()=>{
    const t=document.body.innerText.replace(/\s+/g,' ');
    return {hasHidden:/దాచబడింది|hidden from search/i.test(t),
      hasPending:/ఆమోదం కోసం వేచి|waiting for approval/i.test(t),
      hasUndo:/మళ్లీ చూపించు|Show profile again/i.test(t),
      badge:(t.match(/(ప్రొఫైల్ [^•]{0,40})/)||[])[1]||null};
  });
  const pass = i.hasPending===expect.pending && i.hasHidden===expect.hidden && i.hasUndo===expect.undo;
  console.log(JSON.stringify({label,pass,...i}));
  await ctx.close();
  return pass;
}
const a=await run('PENDING profile (status pending, is_active true)',{status:'pending',is_active:true,tsap_id:ID},{pending:true,hidden:false,undo:false});
const c=await run('HIDDEN profile (status hidden)',{status:'hidden',is_active:false,tsap_id:ID},{pending:false,hidden:true,undo:true});
await b.close();
console.log(a&&c?'BOTH PASS':'FAILED');
process.exit(a&&c?0:1);
