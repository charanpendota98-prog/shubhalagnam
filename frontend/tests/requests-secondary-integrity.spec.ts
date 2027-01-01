import {localeHref} from "./locale-href";
import {test,expect} from './fixtures/api-stub-guard';import fs from 'node:fs';
const owner='TEST-SECONDARY';type Part='credits'|'saved'|'views'|'consent'|'quality';
function data(part:Part,empty=false):any{return ({credits:{tsap_id:owner,credits:3},saved:{tsap_id:owner,count:empty?0:1,saved:empty?[]:[{saved_at:'2026-11-20',profile:{tsap_id:'TEST-CANDIDATE',full_name:'Fictional saved candidate',age:28}}]},views:{tsap_id:owner,total_views:empty?0:4,unique_viewers:empty?0:1,today:empty?0:1,whoviewed_unlocked:true,viewers:empty?[]:[{tsap_id:'TEST-CANDIDATE',full_name:'Fictional viewer',age:28}],viewers_masked:[]},consent:{tsap_id:owner,count:empty?0:2,consents:empty?[]:[{with:'TEST-CANDIDATE',at:'2026-11-20',action:'accept',contact_access_granted:true},{with:'TEST-DECLINED',at:'2026-11-20',action:'decline',contact_access_granted:false}]},quality:{tsap_id:owner,completeness:{percent:64,important_en:['Add your education'],important_telugu:['చదువు వివరాలు ఇవ్వండి']}}})[part]}
const label=(part:Part,lang='en')=>part==='saved'?(lang==='en'?/^Saved/:/^దాచుకున్న/):part==='views'?(lang==='en'?/^Viewers/:/^మీ ప్రొఫైల్‌ను చూసినవారు/):(lang==='en'?/^Send interest$/:/^ఆసక్తి తెలపండి$/);
async function setup(page:any,part:Part,payload:any,mode='ok',lang='en'){let recovered=false,writes=0;let release!:()=>void;const wait=new Promise<void>(r=>release=r);await page.addInitScript(({owner,lang}:any)=>{localStorage.setItem('tsap_id',owner);localStorage.setItem('tsap_lang',lang)},{owner,lang});await page.route('**/api/**',async(r:any)=>{const p=new URL(r.request().url()).pathname;if(r.request().method()!=='GET')writes++;let d:any={success:true,plans:[],templates:[]};if(p==='/api/auth/verify')d={valid:true,tsap_id:owner};if(p.includes('/interest/inbox/'))d={tsap_id:owner,received:[],pending:0,accepted:0,declined:0,expired:0};if(p.includes('/interest/sent/'))d={tsap_id:owner,sent:[],pending:0,accepted:0};if(mode==='sibling'&&p.includes('/credits/'))return r.abort('failed');const kind:Part|undefined=p.includes('/credits/')?'credits':p.includes('/saved/')?'saved':p.includes('/views/')?'views':p.includes('/consent/log/')?'consent':p.endsWith('/quality')?'quality':undefined;if(kind){if(kind===part){if(!recovered&&mode==='delay')await wait;if(!recovered&&mode==='http')return r.fulfill({status:503,json:data(part)});if(!recovered&&mode==='network')return r.abort('failed');d=recovered?data(part):payload}else d=data(kind)}return r.fulfill({json:d})});await page.goto(localeHref('/requests',lang));await page.locator('.requests-nav').getByRole('button',{name:label(part,lang)}).click();return {panel:page.locator('#requests-task-panel'),recover:()=>{recovered=true;release()},writes:()=>writes}}
for(const part of ['credits','saved','views','consent','quality'] as Part[])for(const mode of ['owner','sparse','http','network','shape'])test(`secondary reject ${part} ${mode}`,async({page})=>{let d=data(part);if(mode==='owner')d.tsap_id='OTHER';if(mode==='sparse')d={};if(mode==='shape'){if(part==='credits')d.credits=-1;if(part==='saved')d.saved=[null];if(part==='views')d.whoviewed_unlocked='false';if(part==='consent')d.consents={length:1};if(part==='quality')d.completeness.percent=150}const{panel,recover,writes}=await setup(page,part,d,mode);if(part==='credits')await expect(page.getByRole('button',{name:'Retry credit balance'})).toBeVisible();else await expect(panel.getByRole('alert')).toHaveCount(1);await expect(panel.getByText(/Other owner/)).toHaveCount(0);recover();await (part==='credits'?page.getByRole('button',{name:'Retry credit balance'}):panel.getByRole('button',{name:'Retry',exact:true})).click();if(part==='saved')await expect(panel.getByText('Fictional saved candidate (28y)',{exact:false})).toBeVisible();if(part==='views')await expect(panel.getByText('Fictional viewer',{exact:true})).toBeVisible();if(part==='quality')await expect(panel.getByText('Your profile fields: 64%')).toBeVisible();if(part==='consent'){await expect(panel.getByText(/TEST-CANDIDATE · Access granted/)).toBeVisible();await expect(panel.getByText(/TEST-DECLINED · Access not granted/)).toBeVisible()}if(part==='credits')await expect(page.getByRole('button',{name:'Retry credit balance'})).toHaveCount(0);await expect(panel.getByRole('alert')).toHaveCount(0);expect(writes()).toBe(0)});
for(const lang of ['en','te'])for(const width of [320,390,1280])for(const part of ['saved','views','consent'] as Part[])test(`secondary ready ${part} ${lang} ${width}`,async({page})=>{await page.setViewportSize({width,height:1100});const {panel,writes}=await setup(page,part,data(part),'ok',lang);if(part==='saved'){const name=panel.getByText(lang==='en'?'Fictional saved candidate (28y)':'Fictional saved candidate (28 సం.)',{exact:false});await expect(name).toBeVisible();const box=await name.boundingBox();expect(box!.width).toBeGreaterThan(150);expect(box!.height).toBeLessThan(120);await expect(panel.getByRole('link',{name:lang==='en'?'Profile →':'ప్రొఫైల్ →'})).toHaveAttribute('href',localeHref('/search/TEST-CANDIDATE',lang))}if(part==='views')await expect(panel.getByText('Fictional viewer',{exact:true})).toBeVisible();if(part==='consent')await expect(panel.getByText(/TEST-CANDIDATE/)).toBeVisible();await expect(panel.getByRole('alert')).toHaveCount(0);expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBe(true);expect(writes()).toBe(0);fs.mkdirSync('artifacts/requests-secondary',{recursive:true});await page.screenshot({path:`artifacts/requests-secondary/${part}-${lang}-${width}.png`,fullPage:true})});
for(const part of ['saved','views','consent'] as Part[])test(`secondary genuine empty ${part}`,async({page})=>{const{panel,writes}=await setup(page,part,data(part,true));await expect(panel.getByText(part==='saved'?/No saved profiles yet/:part==='views'?/No viewers have been recorded yet/:/No contact-access event yet/)).toBeVisible();await expect(panel.getByRole('alert')).toHaveCount(0);expect(writes()).toBe(0)});
test('secondary locked viewers stay masked',async({page})=>{const d=data('views');d.whoviewed_unlocked=false;d.viewers=[];d.viewers_masked=[{caste:'Not supplied',district:'Hyderabad',age:28}];const{panel,writes}=await setup(page,'views',d);await expect(panel.getByText('Hidden member',{exact:true})).toBeVisible();await expect(panel.getByText('Hyderabad',{exact:false})).toBeVisible();await expect(panel.getByRole('link',{name:'profile →'})).toHaveCount(0);expect(writes()).toBe(0)});
test('secondary sibling network failure does not hide saved',async({page})=>{const {panel,writes}=await setup(page,'saved',data('saved'),'sibling');await expect(panel.getByText('Fictional saved candidate (28y)',{exact:false})).toBeVisible();expect(writes()).toBe(0)});

for(const part of ['saved','views','consent','quality'] as Part[])test(`secondary delayed state ${part}`,async({page})=>{const{panel,recover,writes}=await setup(page,part,data(part),'delay');await expect(panel.getByRole('status').filter({hasText:part==='saved'?'Loading saved profiles':part==='views'?'Loading profile viewers':part==='consent'?'Loading contact-access history':'Loading profile completeness'})).toBeVisible();recover();await expect(panel.getByRole('status')).toHaveCount(0);await expect(panel.getByRole('alert')).toHaveCount(0);expect(writes()).toBe(0)});
// A behaviour change needs its guard updated in the same commit. The /requests page used
// to let a signed-in member type another account's ID into "Your Profile ID" and load that
// account's dashboard; the stale-ID fix removed that on purpose, so the old test was
// asserting the hole. These two tests keep what the original was built to prove (an earlier
// account's data does not survive into this one) on the path that still exists, and add the
// positive assertion for the new contract, because absence alone would also pass on a page
// that failed to render at all.
test('a stale stored id renders no account data on a signed-out requests page',async({page})=>{
  const STALE='TEST-STALE';
  await page.addInitScript(({STALE}:any)=>{localStorage.setItem('tsap_id',STALE);localStorage.setItem('tsap_lang','en')},{STALE});
  await page.route('**/api/**',async r=>{
    const p=new URL(r.request().url()).pathname;
    let d:any={success:true,plans:[],templates:[]};
    // The stored id is stale: the session does not verify.
    if(p==='/api/auth/verify')d={valid:false};
    if(p.includes('/saved/'))d=data('saved');
    return r.fulfill({json:d});
  });
  await page.goto(localeHref('/requests','en'));
  const idField=page.getByLabel('Your Profile ID',{exact:true});
  await expect(idField).toBeVisible();
  // The field is empty, so nothing is loaded on the stale id's behalf.
  await expect(idField).toHaveValue('');
  await expect(page.getByText('Fictional saved candidate',{exact:false})).toHaveCount(0);
  // The stale id itself is not echoed into the page.
  await expect(page.locator('body')).not.toContainText(STALE);
});

test('signed in there is no id field and no way to load another account',async({page})=>{
  const asked:string[]=[];
  await page.addInitScript(({owner}:any)=>{localStorage.setItem('tsap_id',owner);localStorage.setItem('tsap_lang','en')},{owner});
  await page.route('**/api/**',async r=>{
    const p=new URL(r.request().url()).pathname;
    asked.push(p);
    let d:any={success:true,plans:[],templates:[]};
    if(p==='/api/auth/verify')d={valid:true,tsap_id:owner};
    if(p.includes('/saved/'))d=data('saved');
    return r.fulfill({json:d});
  });
  await page.goto(localeHref('/requests','en'));
  // The positive half: the signed-in dashboard renders and shows this account's data.
  await page.locator('.requests-nav').getByRole('button',{name:/^Saved/}).click();
  await expect(page.getByText('Fictional saved candidate',{exact:false})).toBeVisible();
  // The negative half: no field to type another account into, and no such request was made.
  await expect(page.getByLabel('Your Profile ID',{exact:true})).toHaveCount(0);
  await expect(page.getByRole('button',{name:'Load my dashboard',exact:true})).toHaveCount(0);
  expect(asked.filter(u=>u.includes('NEXT-OWNER'))).toEqual([]);
});
