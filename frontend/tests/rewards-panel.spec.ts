import {test,expect,type Page} from '@playwright/test';
import {localeHref} from './locale-href';
import fs from 'node:fs';
fs.mkdirSync('artifacts/rewards-panel',{recursive:true});

const frames=(page:Page)=>page.evaluate(()=>new Promise<void>(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r()))));
const proPaths=['wallet','earnings','insights','invites'];
const view=(over:Record<string,unknown>={})=>({shadow:true,enabled:true,display:true,balances:{locked:50,pending:55,available:50,cancelled:0},level:'Bronze',qualified_referrals:1,next_level:{name:'Silver',at:5,remaining:4},withdraw_minimum:150,progress_to_minimum:50,can_request_payout:false,payouts_open:false,note_en:'Payout opens soon. Your balance is recorded and safe.',note_te:'చెల్లింపులు త్వరలో ప్రారంభమవుతాయి. మీ బ్యాలెన్స్ భద్రంగా నమోదు అయింది.',statement:[],...over});

async function setup(page:Page,lang:string,rewards:{status?:number;json?:unknown},extra:{byId?:Record<string,{status?:number;json?:unknown}>;holdable?:boolean}={}){
 const state={rewards,hits:0,done:0,hold:false};let release=()=>{};const gate=new Promise<void>(r=>{release=r});
 await page.addInitScript(l=>localStorage.setItem('tsap_lang',l),lang);
 await page.route('**/api/**',async r=>{const p=new URL(r.request().url()).pathname;
  if(p==='/api/referral/lookup')return r.fulfill({json:{success:true,tsap_id:new URL(r.request().url()).searchParams.get('q')||'OTHER1'}});
  if(p.includes('/api/rewards/')){state.hits++;if(state.hold)await gate;const o=extra.byId?.[decodeURIComponent(p.split('/').pop()||'')]||state.rewards;await r.fulfill({status:o.status||200,json:o.json as object});state.done++;return}
  if(/\/referral\/(PROTEST|OTHER1|CAP\d+)$/.test(p))return r.fulfill({json:{ok:true,code:'PROTEST',link:'https://manavivaha.in/r/PROTEST',stats:{wallet:0,pending_payout:0,paid_out:0,qualifying_rewards_total:0,paid_count:0,registrations:0},tier:{key:'BRONZE',icon:''},wallet_can_withdraw:false,commission_rules:{min_payout:150},recent_registrations:[],ledger:[],payouts:[]}});
  const kind=proPaths.find(x=>p.endsWith('/'+x));
  if(kind){const data:Record<string,unknown>={
   wallet:{wallet:0,entries:[],totals:{earned:0,reversed:0,returned:0,pending_payout:0,paid_out:0,lifetime_earned:0},identity:{formula_en:'0',formula_te:'0',expected_wallet:0,actual_wallet:0,reconciles:true},min_payout:150,can_request_payout:false,note_en:'Synthetic ledger only',note_te:'Test ledger'},
   earnings:{rows:[],counts:{registered:0,rewarded:0,waiting:0,reversed:0,invited_only:0},totals:{reward_per_friend:50,rewards_count:0,gross_earned:0,reversed:0,pending_payout:0,paid_out:0,wallet:0},formula_en:'0',formula_te:'0',note_en:'Synthetic calculation',note_te:'Test calculation'},
   insights:{channels:[],best_channel:null,conversion:{clicks:0,registrations:0,rewarded:0,click_to_join_pct:null,join_to_reward_pct:null,small_sample:true,sample_size_note_en:'Too little data',sample_size_note_te:'Test'},followups:[],next_actions:[],note_en:'Synthetic',note_te:'Test'},
   invites:{invites:[]}};return r.fulfill({json:data[kind]})}
  return r.fulfill({json:{success:true,campaigns:[],leaderboard:[],payouts:[]}})});
 return {state,release,open:async()=>{await page.goto(localeHref('/referral?id=PROTEST',lang));await page.getByRole('button',{name:lang==='en'?'💎 Wallet & Sending':'💎 వాలెట్ & పంపడం',exact:true}).click()}};
}

test('panel stays hidden when the server says display is off',async({page})=>{
 const s=await setup(page,'en',{json:view({display:false})});const settled=page.waitForResponse(r=>r.url().includes('/api/rewards/'));await s.open();await settled;await frames(page);
 await expect(page.getByRole('button',{name:'Refresh advanced details',exact:true})).toBeVisible();
 await expect.poll(()=>s.state.hits).toBeGreaterThan(0);await expect(page.getByTestId('rewards-panel')).toHaveCount(0);
});
for(const [name,rw] of [['404',{status:404,json:{detail:'not found'}}],['500',{status:500,json:{detail:'boom'}}],['malformed',{json:{success:true}}],['negative balance',{json:view({balances:{locked:-1,pending:0,available:0,cancelled:0}})}],['string balance',{json:view({balances:{locked:'50',pending:0,available:0,cancelled:0}})}],['zero minimum',{json:view({withdraw_minimum:0})}],['next_level a string',{json:view({next_level:'Silver'})}],['next_level negative remaining',{json:view({next_level:{name:'Silver',at:5,remaining:-1}})}],['next_level missing name',{json:view({next_level:{at:5,remaining:4}})}]] as const)
test(`panel hidden and no invented zero on ${name}`,async({page})=>{
 const s=await setup(page,'en',rw);const settled=page.waitForResponse(r=>r.url().includes('/api/rewards/'));await s.open();await settled;await frames(page);
 await expect(page.getByRole('button',{name:'Refresh advanced details',exact:true})).toBeVisible();
 await expect(page.getByTestId('rewards-panel')).toHaveCount(0);await expect(page.getByText('Your rewards',{exact:false})).toHaveCount(0);
});
test('panel shows server numbers and the honest payout note, no withdraw control',async({page})=>{
 const s=await setup(page,'en',{json:view()});await s.open();
 const p=page.getByTestId('rewards-panel');await expect(p).toBeVisible();
 await expect(p.getByText('Level: Bronze · Qualified referrals: 1',{exact:true})).toBeVisible();
 await expect(p.getByText('₹55',{exact:true})).toBeVisible();await expect(p.getByText('Progress to ₹150: ₹50',{exact:true})).toBeVisible();
 await expect(p.getByText('4 more qualified referrals to reach Silver',{exact:true})).toBeVisible();
 await expect(p.getByText('Payout opens soon. Your balance is recorded and safe.',{exact:true})).toBeVisible();
 await expect(p.getByRole('progressbar')).toHaveAttribute('aria-valuenow','33');
 await expect(p.getByRole('button')).toHaveCount(0);
});
test('top level reached: next_level null still shows the panel without a next-level line',async({page})=>{
 const s=await setup(page,'en',{json:view({level:'Elite',next_level:null})});await s.open();
 const p=page.getByTestId('rewards-panel');await expect(p).toBeVisible();await expect(p.getByText('more qualified referrals',{exact:false})).toHaveCount(0);
});
test('member lookup in place drops the previous member card when the next one has display off',async({page})=>{
 const s=await setup(page,'en',{json:view()},{byId:{OTHER1:{json:view({display:false})}}});await s.open();
 const p=page.getByTestId('rewards-panel');await expect(p).toBeVisible();
 const before=s.state.hits;s.state.hold=true;
 await page.getByLabel('10-digit Phone or TSAP ID',{exact:true}).fill('OTHER1');await page.getByRole('button',{name:'Search',exact:true}).click();
 await expect.poll(()=>s.state.hits).toBeGreaterThan(before);
 // The next member's read is still pending: the old member's card must already be gone.
 await expect(p).toHaveCount(0);s.release();await frames(page);await expect(p).toHaveCount(0);
});
test('member lookup in place shows the next member numbers, not the cached previous ones',async({page})=>{
 const s=await setup(page,'en',{json:view()},{byId:{OTHER1:{json:view({balances:{locked:0,pending:0,available:77,cancelled:0}})}}});await s.open();
 await expect(page.getByTestId('rewards-panel').getByText('₹55',{exact:true})).toBeVisible();
 const before=s.state.hits;s.state.hold=true;
 await page.getByLabel('10-digit Phone or TSAP ID',{exact:true}).fill('OTHER1');await page.getByRole('button',{name:'Search',exact:true}).click();
 await expect.poll(()=>s.state.hits).toBeGreaterThan(before);
 const p=page.getByTestId('rewards-panel');await expect(p.getByText('₹55',{exact:true})).toHaveCount(0);
 s.release();await expect(p.getByText('₹77',{exact:true})).toBeVisible();await expect(p.getByText('₹55',{exact:true})).toHaveCount(0);
});
test('lastGood is capped at 20 members: the oldest card is evicted, a recent one is kept',async({page})=>{
 test.setTimeout(100000);
 const byId:Record<string,{json:unknown}>={};for(let i=1;i<=21;i++)byId['CAP'+i]={json:view({balances:{locked:50,pending:100+i,available:50,cancelled:0}})};   // CAPn shows ₹(100+n), so a card proves which member it belongs to
 const s=await setup(page,'en',{json:view()},{byId});await s.open();
 const p=page.getByTestId('rewards-panel');await expect(p.getByText('₹55',{exact:true})).toBeVisible();
 const look=async(id:string)=>{const before=s.state.hits;await page.getByLabel('10-digit Phone or TSAP ID',{exact:true}).fill(id);await page.getByRole('button',{name:'Search',exact:true}).click();await expect.poll(()=>s.state.hits).toBeGreaterThan(before)};
 // CAP1..CAP21 are 21 members, so CAP1 (the oldest) is evicted and CAP2 is kept.
 for(let i=1;i<=21;i++){await look('CAP'+i);await frames(page)}
 // The number of reads per lookup varies by environment (1 to 5 observed) and late reads can arrive a few hundred ms after the first. Wait until the read counter stops moving and every read has been answered before holding, or CAP21 is never remembered and CAP1 survives by accident.
 {let last=-1,settled=false;for(let i=0;i<50&&!settled;i++){await frames(page);settled=s.state.hits===last&&s.state.done===s.state.hits;last=s.state.hits}expect(settled,'reads never settled').toBe(true)}
 s.state.hold=true;
 await look('CAP2');await expect(p.getByText('₹102',{exact:true})).toBeVisible();await expect(p.getByText('₹101',{exact:true})).toHaveCount(0);   // recent member: served from the cache while the read is held
 await look('CAP1');await frames(page);await frames(page);await expect(p).toHaveCount(0);   // frames first, so a 0 here is not a mid-transition blink. Stale-read policy: a read for a member with no remembered card draws nothing until it returns
 // evicted member: nothing is drawn until the read returns
 s.release();await expect(p.getByText('₹101',{exact:true})).toBeVisible();
});
test('lastGood keeps the card on screen while a remounted page refetches',async({page})=>{
 const s=await setup(page,'en',{json:view()},{});await s.open();
 const p=page.getByTestId('rewards-panel');await expect(p).toBeVisible();
  const before=s.state.hits;s.state.hold=true;
 await page.evaluate(()=>{(window as any).__kept='yes'});
 await page.getByRole('button',{name:'తెలుగులో చూపించండి',exact:true}).click();
 await expect(page.locator('html')).toHaveAttribute('lang','te-IN');
 // The second read is held open, so a visible card here can only come from the cache.
 await expect.poll(()=>s.state.hits).toBeGreaterThan(before);
 await expect(page.getByTestId('rewards-panel')).toBeVisible();await expect(page.getByTestId('rewards-panel').getByText('బ్రాంజ్',{exact:false})).toBeVisible();
 s.release();await expect(page.getByTestId('rewards-panel')).toBeVisible();expect(await page.evaluate(()=>(window as any).__kept)).toBe('yes');
});
for(const [from,to] of [['en','te'],['te','en']] as const)test(`language switch ${from} to ${to} keeps rewards data`,async({page})=>{
 const s=await setup(page,from,{json:view()});await s.open();
 const p=page.getByTestId('rewards-panel');await expect(p).toBeVisible();
 await page.evaluate(()=>{(window as any).__kept='yes'});
 await page.getByRole('button',{name:from==='te'?'Show in English':'తెలుగులో చూపించండి',exact:true}).click();
 await expect(page.locator('html')).toHaveAttribute('lang',to==='te'?'te-IN':'en-IN');
 await expect(p).toBeVisible();expect(await page.evaluate(()=>(window as any).__kept)).toBe('yes');
 if(to==='te'){await expect(p.getByText('బ్రాంజ్',{exact:false})).toBeVisible();await expect(p.getByText('చెల్లింపులు త్వరలో ప్రారంభమవుతాయి. మీ బ్యాలెన్స్ భద్రంగా నమోదు అయింది.',{exact:true})).toBeVisible()}
 else{await expect(p.getByText('Payout opens soon. Your balance is recorded and safe.',{exact:true})).toBeVisible()}
 await expect(p.getByText('₹55',{exact:true})).toBeVisible();await page.waitForTimeout(800);await expect(p).toBeVisible();
});
for(const lang of ['en','te'])for(const width of [320,1280])test(`rewards panel pixels ${lang} ${width}`,async({page})=>{
 await page.setViewportSize({width,height:900});await page.emulateMedia({reducedMotion:'reduce'});
 const s=await setup(page,lang,{json:view()});await s.open();const p=page.getByTestId('rewards-panel');await expect(p).toBeVisible();
 await p.evaluate(e=>e.scrollIntoView({block:'center',behavior:'instant'}));await page.screenshot({path:`artifacts/rewards-panel/rewards-${lang}-${width}.png`});
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBeTruthy();
});
