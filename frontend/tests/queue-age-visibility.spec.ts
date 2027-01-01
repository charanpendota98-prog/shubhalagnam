import {localeHref} from "./locale-href";
import {grantControlSession} from "./fixtures/control-session";
import { test, expect, type Page } from './fixtures/api-stub-guard';
import path from "node:path";
import fs from "node:fs";
const evidence=path.join(process.cwd(),"artifacts","queue-age");fs.mkdirSync(evidence,{recursive:true});

/** The dashboard with a queue that has been waiting, or with an older payload
 *  that carries no age at all. Counts only: no member record is ever rendered. */
async function fixture(page:Page, lang="en", opts:{photosPending?:number, photoHours?:number|null, profileHours?:number|null, withAging?:boolean}={}) {
 const {photosPending=19, photoHours=300, profileHours=312.4, withAging=true}=opts;
 await page.addInitScript(l=>localStorage.setItem("tsap_lang",l),lang);
 await grantControlSession(page);
 await page.route('**/api/**',async route=>{
  const u=new URL(route.request().url());let json:any={success:true};
  if(u.pathname==='/api/control/me')json={role:'owner',username:'synthetic-owner',csrf:'synthetic-only'};
  if(u.pathname==='/api/control/analytics'){
   json={role:'owner',
    totals:{profiles:19,pending:19,approved:0,rejected:0,with_photo:19,recorded_checks:0,males:0,females:0,open_reports:0,photos_pending:photosPending,interests:0,posts:0},
    signups:{today:0,last_7d:0,series:[]},top_castes:[],top_states:[],top_districts:[]};
   if(withAging)json.queue_aging={buckets:[],oldest_pending_hours:profileHours,photos:{oldest_pending_hours:photoHours,pending_with_date:photosPending}};
  }
  return route.fulfill({json});
 });
}
async function open(page:Page,lang="en"){await page.goto(localeHref('/control',lang));await expect(page.getByRole('button',{name:/Overview|అవలోకనం/})).toBeVisible();}

for(const [lang,oldest,profileAge] of [["en","oldest 12d 12h","oldest 13d 0h"],["te","పాతది 12 రో 12 గం","పాతది 13 రో 0 గం"]] as const){
 test(`the queue shows how long it has waited, ${lang}`,async({page})=>{
  await page.setViewportSize({width:390,height:900});
  await fixture(page,lang);await open(page,lang);
  const chip=page.getByRole('link').filter({hasText:lang==='en'?'Photo review':'ఫోటో రివ్యూ'});
  await expect(chip).toContainText('19');
  await expect(chip).toContainText(oldest);
  await expect(page.getByText(profileAge)).toBeVisible();
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
  await page.screenshot({path:path.join(evidence,`${lang}-390.png`),fullPage:true});
 });
}

test('an empty queue shows a count and no age',async({page})=>{
 await fixture(page,'en',{photosPending:0,photoHours:null,profileHours:null});await open(page,'en');
 await expect(page.getByRole('link').filter({hasText:'Photo review'})).toContainText('0');
 await expect(page.getByText(/^oldest /)).toHaveCount(0);
});

test('a payload with no queue age still renders the dashboard',async({page})=>{
 await fixture(page,'en',{withAging:false});await open(page,'en');
 await expect(page.getByRole('link').filter({hasText:'Photo review'})).toContainText('19');
 await expect(page.getByText(/^oldest /)).toHaveCount(0);
});
