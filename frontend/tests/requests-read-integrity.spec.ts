import {localeHref} from "./locale-href";
import {test,expect} from './fixtures/api-stub-guard';
import fs from 'node:fs';
const owner='TEST-REQUESTS';
function list(kind='inbox',empty=false):any {const status='pending',row={request_id:'TEST-REQ',from_id:kind==='inbox'?'TEST-CANDIDATE':owner,to_id:kind==='inbox'?owner:'TEST-CANDIDATE',status,requester:{tsap_id:'TEST-CANDIDATE',full_name:'Fictional request',age:28},profile:{tsap_id:'TEST-CANDIDATE',full_name:'Fictional request',age:28},...(kind==='inbox'?{actions:['accept','decline']}:{})};return {tsap_id:owner,pending:empty?0:1,accepted:0,declined:0,expired:0,[kind==='inbox'?'received':'sent']:empty?[]:[row]}}
async function setup(page:any,kind:string,lang:string,payload:any,mode='ok') {let recovered=false,writes=0;let release!:()=>void;const pending=new Promise<void>(r=>release=r);await page.addInitScript(({owner,lang}:any)=>{localStorage.setItem('tsap_id',owner);localStorage.setItem('tsap_lang',lang)},{owner,lang});await page.route('**/api/**',async(r:any)=>{const p=new URL(r.request().url()).pathname;if(!['GET','HEAD'].includes(r.request().method()))writes++;if(p==='/api/auth/verify')return r.fulfill({json:{valid:true,tsap_id:owner}});if(p===`/api/interest/${kind}/${owner}`){if(mode==='delay'&&!recovered)await pending;if(mode==='http'&&!recovered)return r.fulfill({status:503,json:{detail:'Fictional failure'}});if(mode==='network'&&!recovered)return r.abort('failed');return r.fulfill({json:recovered?list(kind):payload})}if(p.includes('/interest/inbox/'))return r.fulfill({json:list('inbox',true)});if(p.includes('/interest/sent/'))return r.fulfill({json:list('sent',true)});if(mode==='sibling'&&p.includes('/credits/'))return r.abort('failed');return r.fulfill({json:{success:true,credits:3,plans:[],saved:[],templates:[]}})});await page.goto(localeHref('/requests',lang));if(kind==='sent')await page.locator('.requests-nav').getByRole('button',{name:lang==='en'?/^Sent(?: \(|$)/:/^పంపిన రిక్వెస్ట్‌లు/}).click();return {panel:page.locator('#requests-task-panel'),writes:()=>writes,recover:()=>{recovered=true;release()}}}
for(const lang of ['en','te'])for(const width of [320,390,1280])for(const kind of ['inbox','sent'])test(`requests failure retry ${kind} ${lang} ${width}`,async({page})=>{await page.setViewportSize({width,height:1200});const{panel,writes,recover}=await setup(page,kind,lang,{},'http');await expect(panel.getByRole('alert')).toBeVisible();await expect(panel.getByText(/No requests yet|No interest sent yet/)).toHaveCount(0);fs.mkdirSync('artifacts/requests-read-integrity',{recursive:true});await page.screenshot({path:`artifacts/requests-read-integrity/error-${kind}-${lang}-${width}.png`});recover();await panel.getByRole('button',{name:lang==='en'?'Retry requests':'మళ్లీ ప్రయత్నించండి',exact:true}).focus();await page.keyboard.press('Enter');await expect(panel.getByText('Fictional request (28y)',{exact:true})).toBeVisible();await expect(panel.getByRole('alert')).toHaveCount(0);expect(await page.locator('.requests-nav svg').count()).toBe(6);if(kind==='inbox')await expect(panel.getByText(lang==='te'?'ఈ ప్రొఫైల్‌లో ఇతర వివరాలు ఇవ్వలేదు.':'No other profile details were supplied.',{exact:true})).toBeVisible();if(lang==='te'){await expect(page.locator('.requests-nav')).not.toContainText(/requests|Interest|Saved|Viewers|Plans|Credits/);await expect(page.locator('.mv-stage')).not.toContainText(/Owner|contact|in-app/);await page.locator('.requests-rules summary').click();await expect(page.locator('.requests-rules')).not.toContainText(/Consent|credits|delivery|Owner|Interest|accept|Decline|Paid|profile/);await page.locator('.requests-rules summary').click()}expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBe(true);expect(writes()).toBe(0);await page.screenshot({path:`artifacts/requests-read-integrity/ready-${kind}-${lang}-${width}.png`})});
for(const kind of ['inbox','sent'])for(const mode of ['http','sparse','owner','array','row-owner','profile','observations','counts','status','duplicate','empty','network','delay','sibling'])test(`requests payload ${kind} ${mode}`,async({page})=>{let d=list(kind);const key=kind==='inbox'?'received':'sent';if(mode==='sparse')d={};if(mode==='owner')d.tsap_id='OTHER';if(mode==='array')d[key]={length:1};if(mode==='row-owner')d[key][0][kind==='inbox'?'to_id':'from_id']='OTHER';if(mode==='profile')d[key][0][kind==='inbox'?'requester':'profile'].full_name={bad:true};if(mode==='observations')d[key][0].observations={length:1};if(mode==='counts')d.pending='1';if(mode==='status')d[key][0].status='invented';if(mode==='duplicate')d[key].push(d[key][0]);if(mode==='empty')d=list(kind,true);const{panel,writes,recover}=await setup(page,kind,'en',d,mode);if(mode==='empty'){await expect(panel.getByText(kind==='inbox'?'No requests yet. Post your profile to 1 channel — reach grows.':/No interest sent yet/)).toBeVisible();await expect(panel.getByRole('alert')).toHaveCount(0)}else if(mode==='sibling'){await expect(panel.getByText('Fictional request (28y)',{exact:true})).toBeVisible()}else if(mode==='delay'){await expect(page.getByTestId('list-status')).toHaveText('Loading your interest requests.');await expect(panel).toHaveAttribute('aria-busy','true');recover();await expect(panel).not.toHaveAttribute('aria-busy','true');await expect(panel.getByText('Fictional request (28y)',{exact:true})).toBeVisible()}else{await expect(panel.getByRole('alert')).toBeVisible();await expect(panel.getByText('Fictional request (28y)',{exact:true})).toHaveCount(0);recover();await panel.getByRole('button',{name:'Retry requests',exact:true}).click();await expect(panel.getByText('Fictional request (28y)',{exact:true})).toBeVisible()}await expect(page.getByRole('heading',{name:'Something went wrong'})).toHaveCount(0);expect(writes()).toBe(0)});
// Same class of change as the secondary suite: the stale-ID fix removed the signed-in
// member's ability to type another account's id and load that dashboard, so this guard now
// proves the property - an earlier account's data does not survive into this one - on the
// paths that still exist, with a positive half so absence alone cannot pass.
test('a stale stored id renders no request data on a signed-out requests page',async({page})=>{
  const STALE='TEST-STALE-REQ';
  await page.addInitScript(({STALE}:any)=>{localStorage.setItem('tsap_lang','en');localStorage.setItem('tsap_id',STALE)},{STALE});
  await page.route('**/api/**',async r=>{
    const p=new URL(r.request().url()).pathname;
    if(p==='/api/auth/verify')return r.fulfill({json:{valid:false}});
    if(p.includes('/interest/inbox/'))return r.fulfill({json:list()});
    return r.fulfill({json:{success:true,plans:[],templates:[],saved:[]}});
  });
  await page.goto(localeHref('/requests','en'));
  const idField=page.getByLabel('Your Profile ID',{exact:true});
  await expect(idField).toBeVisible();
  await expect(idField).toHaveValue('');
  await expect(page.getByText('Fictional request (28y)',{exact:true})).toHaveCount(0);
  await expect(page.locator('body')).not.toContainText(STALE);
});

test('a late response from an earlier read is ignored after a second refresh',async({page})=>{
  let release!:()=>void;const pending=new Promise<void>(r=>release=r);
  await page.addInitScript(({owner}:any)=>{localStorage.setItem('tsap_lang','en');localStorage.setItem('tsap_id',owner)},{owner});
  let inboxCalls=0,staleDelivered=false;
  await page.route('**/api/**',async r=>{
    const p=new URL(r.request().url()).pathname;
    if(p==='/api/auth/verify')return r.fulfill({json:{valid:true,tsap_id:owner}});
    if(p.includes('/interest/inbox/')){
      inboxCalls++;
      // The first read is slow and carries the fictional request; the second is empty.
      if(inboxCalls===1){await pending;const resp=await r.fulfill({json:list()});staleDelivered=true;return resp}
      return r.fulfill({json:list('inbox',true)});
    }
    if(p.includes('/interest/sent/'))return r.fulfill({json:list('sent',true)});
    // The credits read fails, which is what puts a real second refresh within reach.
    if(p.includes('/api/credits/'))return r.fulfill({status:503,json:{detail:'Fictional failure'}});
    return r.fulfill({json:{success:true,plans:[],templates:[],saved:[]}});
  });
  await page.goto(localeHref('/requests','en'));
  await expect.poll(()=>inboxCalls).toBe(1);
  // A real in-page action starts a second read, which is the only way two reads overlap now.
  await page.getByRole('button',{name:'Retry credit balance',exact:true}).click();
  await expect.poll(()=>inboxCalls).toBeGreaterThan(1);
  await expect(page.getByText('No requests yet. Post your profile to 1 channel — reach grows.',{exact:true})).toBeVisible();
  // The earlier read arrives after the second one has already answered: it must be ignored.
  release();
  // Deterministic: assert only once the stale response has actually been delivered to the page.
  await expect.poll(()=>staleDelivered).toBe(true);
  await expect(page.getByText('Fictional request (28y)',{exact:true})).toHaveCount(0);
  await expect(page.getByText('No requests yet. Post your profile to 1 channel — reach grows.',{exact:true})).toBeVisible();
});

test('signed in there is no way to load another account from the requests page',async({page})=>{
  const asked:string[]=[];
  await page.addInitScript(({owner}:any)=>{localStorage.setItem('tsap_lang','en');localStorage.setItem('tsap_id',owner)},{owner});
  await page.route('**/api/**',async r=>{
    const p=new URL(r.request().url()).pathname;
    asked.push(p);
    if(p==='/api/auth/verify')return r.fulfill({json:{valid:true,tsap_id:owner}});
    if(p.includes('/interest/inbox/'))return r.fulfill({json:list()});
    return r.fulfill({json:{success:true,plans:[],templates:[],saved:[]}});
  });
  await page.goto(localeHref('/requests','en'));
  await expect(page.getByText('Fictional request (28y)',{exact:true})).toBeVisible();
  await expect(page.getByLabel('Your Profile ID',{exact:true})).toHaveCount(0);
  await expect(page.getByRole('button',{name:'Load my dashboard',exact:true})).toHaveCount(0);
  expect(asked.filter(u=>u.includes('NEXT'))).toEqual([]);
});
