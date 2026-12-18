import {localeHref} from "./locale-href";
import {test,expect} from '@playwright/test';
import fs from 'node:fs';
const owner='TEST-BRIEFING';
function brief(empty=false):any{return {success:true,tsap_id:owner,summary_en:`${empty?0:1} profiles to review`,summary_telugu:`పరిశీలించడానికి ${empty?0:1} ప్రొఫైళ్లు`,matches:empty?[]:[{tsap_id:'TEST-CANDIDATE',profile:{tsap_id:'TEST-CANDIDATE',full_name:'Fictional candidate',age:26,district:'Hyderabad'},is_new:true,observations:['Fictional supplied detail']}],mutual:{interests_received:empty?0:2,profile_views:empty?0:3},nudge:{percent:65,verdict_telugu:'ఇంకా నింపాల్సిన వివరాలను పరిశీలించండి.'},tips:[{priority:1,telugu:'ఫోటో జోడించాలా వద్దా అనేది మీ ఇష్టం.',en:'Adding a photo is optional.',cta:'/me'}]}}
async function setup(page:any,lang:string,payload:any,mode='ok'){
 let reads=0,writes=0,recovered=false;let release!:()=>void;const delayed=new Promise<void>(resolve=>release=resolve);const errors:string[]=[];page.on('pageerror',(e:any)=>errors.push(e.message));await page.addInitScript(({owner,lang}:any)=>{localStorage.setItem('tsap_id',owner);localStorage.setItem('tsap_lang',lang)},{owner,lang});
 await page.route('**/api/**',async(r:any)=>{const p=new URL(r.request().url()).pathname;if(!['GET','HEAD'].includes(r.request().method()))writes++;
 if(p==='/api/auth/verify')return r.fulfill({json:{valid:true,tsap_id:owner}});
 if(p.includes('/assistant/briefing/')){reads++;if(mode==='delay'&&!recovered)await delayed;if(mode==='http'&&!recovered)return r.fulfill({status:503,json:{}});if(mode==='network'&&!recovered)return r.abort('failed');return r.fulfill({json:recovered?brief():payload})}return r.fulfill({json:{success:true,items:[]}})});
 await page.goto(localeHref('/me',lang));await page.locator('.account-activity summary').click();const heading=page.getByRole('heading',{name:lang==='te'?'పరిశీలించడానికి ప్రొఫైళ్లు':'Profiles to review',exact:true});return {panel:heading.locator('xpath=ancestor::section[1]'),errors,writes:()=>writes,reads:()=>reads,recover:()=>{recovered=true;release()}};
}
for(const lang of ['en','te'])for(const width of [320,390,1280])test(`briefing error retry ${lang} ${width}`,async({page})=>{
 await page.setViewportSize({width,height:1600});const{panel,errors,writes,recover}=await setup(page,lang,{},'http');await expect(panel.getByRole('alert')).toBeVisible();await expect(panel.getByText('0%')).toHaveCount(0);fs.mkdirSync('artifacts/briefing-read-integrity',{recursive:true});await panel.screenshot({path:`artifacts/briefing-read-integrity/error-${lang}-${width}.png`});const refresh=panel.getByRole('button');recover();await refresh.focus();await page.keyboard.press('Enter');await expect(panel.getByRole('alert')).toHaveCount(0);await expect(panel.getByText('Fictional candidate',{exact:false})).toBeVisible();expect(errors).toEqual([]);expect(writes()).toBe(0);expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBe(true);await panel.screenshot({path:`artifacts/briefing-read-integrity/ready-${lang}-${width}.png`});
});
for(const mode of ['sparse','owner','matches-object','tips-object','profile-null','observations-object','string-count','negative','fraction','percent','duplicate','bad-id','self','mismatch','bad-tip','empty','network','delay'])test(`briefing payload ${mode}`,async({page})=>{
 let d=brief();if(mode==='sparse')d={};if(mode==='owner')d.tsap_id='OTHER';if(mode==='matches-object')d.matches={length:1};if(mode==='tips-object')d.tips={length:1};if(mode==='profile-null')d.matches[0].profile=null;if(mode==='observations-object')d.matches[0].observations={length:1};if(mode==='string-count')d.mutual.profile_views='3';if(mode==='negative')d.mutual.interests_received=-1;if(mode==='fraction')d.nudge.percent=1.5;if(mode==='percent')d.nudge.percent=101;if(mode==='duplicate')d.matches.push(d.matches[0]);if(mode==='bad-id')d.matches[0].tsap_id='../unexpected';if(mode==='self')d.matches[0].tsap_id=owner;if(mode==='mismatch')d.matches[0].profile.tsap_id='OTHER';if(mode==='bad-tip')d.tips[0].cta='https://example.invalid';if(mode==='empty')d=brief(true);
 const{panel,errors,writes,recover}=await setup(page,'en',d,mode);
 if(mode==='empty'){await expect(panel.getByText('0 profiles to review',{exact:true})).toBeVisible();await expect(panel.getByText('65%',{exact:true})).toBeVisible();await expect(panel.getByRole('alert')).toHaveCount(0)}
 else if(mode==='delay'){await expect(panel.getByRole('status')).toBeVisible();recover();await expect(panel.getByText('Fictional candidate',{exact:false})).toBeVisible()}
 else{await expect(panel.getByRole('alert')).toBeVisible();await expect(panel.getByText('Fictional candidate',{exact:false})).toHaveCount(0);recover();await panel.getByRole('button').click();await expect(panel.getByText('Fictional candidate',{exact:false})).toBeVisible()}
 expect(errors).toEqual([]);expect(writes()).toBe(0);
});
test('briefing ignores a superseded response across a language switch',async({page})=>{
 /* The contract changed on 2026-12-18: a route with an /en twin now NAVIGATES when the
    language is switched, so the choice lives in the address and survives a reload. That
    removes the race this test used to exercise - the document is replaced, so there is no
    in-flight request left on the page the member is looking at. Every route that used to
    swap in place has a twin (36 static routes and the dynamic shapes were checked), so
    in-place switching is unreachable rather than merely unused.

    What protects the old property now, stated rather than assumed:
    - the reload is the guard: a response to a request issued by the previous document
      cannot paint into the new one;
    - tests/language-switch.spec.ts asserts the address changes and survives a reload on
      eleven routes, which is what makes the reload the mechanism rather than a hope;
    - this test still asserts the stale payload never renders, because a stale response can
      also arrive from a retry, not only from a language change.
    The assertions below are non-empty and language-specific on purpose: an empty-to-empty
    comparison passes for the wrong reason. */
 let release!:()=>void;const pending=new Promise<void>(resolve=>release=resolve);let started=false,reads=0;
 await page.addInitScript(()=>{localStorage.setItem('tsap_id','TEST-BRIEFING');localStorage.setItem('tsap_lang','en')});
 await page.route('**/api/**',async r=>{const p=new URL(r.request().url()).pathname;if(p==='/api/auth/verify')return r.fulfill({json:{valid:true,tsap_id:owner}});if(p.includes('/assistant/briefing/')){reads++;const d=brief();if(reads===1){started=true;await pending;d.summary_telugu='STALE SUMMARY'}else d.summary_telugu='CURRENT SUMMARY';return r.fulfill({json:d})}return r.fulfill({json:{success:true,items:[]}})});
 await page.goto(localeHref('/me','en'));await page.locator('.account-activity summary').click();await expect.poll(()=>started).toBe(true);
 await page.getByRole('button',{name:'తెలుగులో చూపించండి',exact:true}).first().click();
 // The address is the assertion: the toggle navigates to the Telugu twin of /me.
 await page.waitForURL(u=>u.pathname==='/me',{timeout:15_000});await page.waitForTimeout(900);
 expect(new URL(page.url()).pathname).toBe('/me');
 expect(await page.evaluate(()=>document.documentElement.lang)).toBe('te-IN');
 await page.locator('.account-activity summary').click();
 // Non-empty and language-specific: a page that never switched cannot show this heading.
 await expect(page.getByRole('heading',{name:'పరిశీలించడానికి ప్రొఫైళ్లు',exact:true})).toBeVisible();
 await expect(page.getByText('CURRENT SUMMARY',{exact:true})).toBeVisible();
 release();await page.waitForTimeout(350);
 await expect(page.getByText('CURRENT SUMMARY',{exact:true})).toBeVisible();
 await expect(page.getByText('STALE SUMMARY',{exact:true})).toHaveCount(0);
});
