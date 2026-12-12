import {localeHref} from "./locale-href";
import {test,expect} from '@playwright/test';
import fs from 'node:fs';
const out='artifacts/mv-home-working-review';fs.mkdirSync(out,{recursive:true});const before=process.env.HOME_BASELINE==='1';
for(const lang of ['te','en'])for(const width of [320,390,1280])test(`homepage ${lang} ${width}`,async({page})=>{
await page.setViewportSize({width,height:1000});await page.emulateMedia({reducedMotion:'reduce'});await page.addInitScript(l=>localStorage.setItem('tsap_lang',l),lang);const errors:string[]=[],writes:string[]=[];page.on('pageerror',e=>errors.push(e.message));await page.route('**/api/**',r=>{const path=new URL(r.request().url()).pathname;if(r.request().method()!=='GET'){writes.push(path);return r.fulfill({json:{success:true}})}if(path==='/api/meta/home-stats')return r.fulfill({json:{free_first:3,plans:[{code:'S_99',price:99,profiles:5},{code:'S_199',price:199,profiles:12},{code:'S_299',price:299,profiles:25},{code:'S_499',price:499,profiles:50}]}});return r.fulfill({json:{success:true,items:[],stories:[],vendors:[],teasers:[],rows:[],ads:[]}})});
await page.goto(localeHref('/',lang));await expect(page.locator('.wedding-editorial h1')).toBeVisible();await page.evaluate(()=>document.fonts.ready);await expect(page.locator('.wedding-motion img')).toHaveCount(2);
for(const[part,selector]of [['hero','.wedding-editorial'],['search','.wedding-editorial__search'],['chips','.home-search-card__chips'],['guide','.wedding-note'],['faq','.hp-faq'],['footer','.hp-cta'],['rules','.hp-trust'],['how','.hp-steps']]){const el=page.locator(selector).first();if(await el.count()){await el.evaluate(e=>window.scrollTo({top:Math.max(0,e.getBoundingClientRect().top+scrollY-100),behavior:'instant'}));await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));await page.screenshot({animations:'disabled',path:`${out}/${lang}-${width}-${part}-${before?'before':'after'}.png`});}}
await page.screenshot({animations:'disabled',fullPage:true,path:`${out}/${lang}-${width}-full-${before?'before':'after'}.png`});
// Wedding gallery carousel was replaced by WeddingHeroMotion; active motion behavior is covered by hero-wedding-motion.spec.ts.
const minLabel=lang==='te'?'కనిష్ఠ వయస్సు':'Min Age',maxLabel=lang==='te'?'గరిష్ఠ వయస్సు':'Max Age';const s=page.locator('.home-search-card');await s.getByRole('button',{name:lang==='te'?'వధువు':'Bride',exact:true}).click();await expect(s.getByRole('button',{name:lang==='te'?'వధువు':'Bride',exact:true})).toHaveAttribute('aria-pressed','true');await s.getByLabel(maxLabel,{exact:true}).selectOption('25');await s.getByLabel(minLabel,{exact:true}).selectOption('30');await expect(s.getByLabel(maxLabel,{exact:true})).toHaveValue('30');await expect(s.getByRole('status')).toBeVisible();await s.getByLabel(/^(Place|ప్రదేశం)$/).selectOption('NRI');await Promise.all([page.waitForURL(/\/matches\?/),s.getByRole('button',{name:lang==='te'?'సంబంధాలు చూడండి':'Find profiles',exact:true}).click()]);const q=new URL(page.url()).searchParams;expect(q.get('gender')).toBe('Bride');expect(q.get('age_min')).toBe('30');expect(q.get('age_max')).toBe('30');expect(q.get('nri_only')).toBe('true');
await page.goto(localeHref('/',lang));const faq=page.locator('.hp-faq');if(await faq.count()){const bs=faq.getByRole('button');await bs.nth(1).click();await expect(bs.nth(1)).toHaveAttribute('aria-expanded','true');await bs.nth(1).click();await expect(bs.nth(1)).toHaveAttribute('aria-expanded','false');}

if(!before){
 const card=page.locator('.home-search-card');
 const place=card.getByLabel(lang==='te'?'ప్రదేశం':'Place',{exact:true});
 await place.selectOption('TS');
 await expect(place).toHaveValue('TS');
 await expect(card.locator('.home-search-card__place')).not.toContainText(/[0-9]/);
 await card.getByRole('button',{name:lang==='te'?'వరుడు':'Groom',exact:true}).click();
 await expect(card.getByRole('button',{name:lang==='te'?'వరుడు':'Groom',exact:true})).toHaveAttribute('aria-pressed','true');
 const community=card.locator('.home-search-card__caste button[aria-haspopup]'),district=card.locator('.home-search-card__district button[aria-haspopup]');
 await community.click();
 const ci=card.getByRole('textbox',{name:lang==='te'?'కులం లేదా ఉపకులం వెతకండి':'Search communities or sub-communities',exact:true});
 await ci.fill('Fictional-no-community-987');
 await expect(card.getByText(lang==='te'?'ఫలితాలు లేవు':'No matches found',{exact:true})).toBeVisible();
 await page.screenshot({animations:'disabled',path:`${out}/${lang}-${width}-community-empty.png`});
 await ci.fill('Reddy');
 await card.getByRole('option',{name:/Reddy/}).click();
 await district.click();
 const di=card.getByRole('textbox',{name:lang==='te'?'జిల్లా పేరు టైప్ చేయండి':'Search district / city',exact:true});
 await di.fill('Hyderabad');
 await di.evaluate(e=>window.scrollTo({top:e.getBoundingClientRect().top+scrollY-220,behavior:'instant'}));
 await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
 await page.screenshot({animations:'disabled',path:`${out}/${lang}-${width}-district.png`});
 await card.getByRole('option',{name:new RegExp(lang==='te'?'హైదరాబాద్':'Hyderabad')}).click();
 await card.getByLabel(minLabel,{exact:true}).selectOption('24');
 await card.getByLabel(maxLabel,{exact:true}).selectOption('28');
 await Promise.all([page.waitForURL(/\/matches\?/),card.getByRole('button',{name:lang==='te'?'సంబంధాలు చూడండి':'Find profiles',exact:true}).click()]);
 const aq=new URL(page.url()).searchParams;expect(aq.get('gender')).toBe('Groom');expect(aq.get('state')).toBe('TS');expect(aq.get('district')).toBe('Hyderabad');expect(aq.get('caste')).toBe('Reddy');expect(aq.get('age_min')).toBe('24');expect(aq.get('age_max')).toBe('28');
 await page.goto(localeHref('/',lang));const main=page.locator('.home-search-card');const hMin=lang==='te'?'కనిష్ఠ ఎత్తు':'Min Height',hMax=lang==='te'?'గరిష్ఠ ఎత్తు':'Max Height';await main.getByLabel(hMax,{exact:true}).selectOption("5'0\"");await main.getByLabel(hMin,{exact:true}).selectOption("5'5\"");await expect(main.getByLabel(hMax,{exact:true})).toHaveValue("5'5\"");await main.getByRole('status').scrollIntoViewIfNeeded();await page.screenshot({animations:'disabled',path:`${out}/${lang}-${width}-range.png`});
 await page.goto(localeHref('/',lang));const fq=page.locator('.hp-faq');if(await fq.count()){await fq.getByRole('button').nth(1).click();const id=await fq.getByRole('button').nth(1).getAttribute('aria-controls');expect(id).toBe('home-faq-answer-1');await expect(page.locator('#'+id)).toBeVisible();await fq.locator('..').evaluate(e=>window.scrollTo({top:e.getBoundingClientRect().top+scrollY-100,behavior:'instant'}));await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));await page.screenshot({animations:'disabled',path:`${out}/${lang}-${width}-faq-open.png`});}
}
expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBeTruthy();expect(errors).toEqual([]);expect(writes).toEqual([]);
fs.writeFileSync(`${out}/${lang}-${width}-metrics-${before?'before':'after'}.json`,JSON.stringify(await page.locator('.home-page').evaluate(e=>Array.from(e.querySelectorAll('button,select,p,label')).filter(x=>x.getBoundingClientRect().height).map(x=>({tag:x.tagName,text:(x.textContent||'').slice(0,80),size:getComputedStyle(x).fontSize,w:x.getBoundingClientRect().width,h:x.getBoundingClientRect().height}))),null,2));
});
