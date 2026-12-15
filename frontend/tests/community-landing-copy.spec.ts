import {localeHref} from "./locale-href";
import {test,expect} from '@playwright/test';import fs from 'node:fs';
const out='artifacts/community-landing-copy';fs.mkdirSync(out,{recursive:true});
for(const lang of ['en','te'])for(const width of [320,1280])for(const role of ['bride','groom'])test(`community copy ${lang} ${width} ${role}`,async({page})=>{await page.setViewportSize({width,height:1000});await page.addInitScript(l=>localStorage.setItem('tsap_lang',l),lang);const errors:string[]=[];page.on('pageerror',e=>errors.push(e.message));await page.route('**/api/**',r=>r.fulfill({json:{success:true,items:[],links:[]}}));await page.goto(localeHref(`/castes/brahmin-${role}`,lang));await expect(page.locator('h1')).toContainText(lang==='te'?(role==='bride'?'వధువు సంబంధాలు':'వరుడు సంబంధాలు'):`${role==='bride'?'Bride':'Groom'} Matrimony`);await expect(page.getByRole('navigation',{name:lang==='te'?'బ్రెడ్‌క్రంబ్':'Breadcrumb',exact:true})).toHaveCount(1);await expect(page.locator('main nav')).toHaveCount(1);await expect(page.getByRole('link',{name:lang==='te'?'ప్లాన్లు చూడండి →':'See plans →',exact:true})).toHaveAttribute('href',localeHref("/pricing",lang));// The money-truth change removed the price claim from the caste meta description, so this
// guard now proves what the page says instead: the free-request offer, and no price figure.
const descriptions=await page.locator('meta[name="description"]').evaluateAll(ns=>ns.map(n=>n.getAttribute('content')||''));
console.log('DIAG url=' + page.url() + ' count=' + descriptions.length);
for (const d of descriptions) console.log('DIAG meta=' + JSON.stringify(d));
// Tie to the claim, not to a sentence: the free-request offer is stated, no price figure is,
// and the pricing disclosure points a reader at the pricing page rather than quoting money.
expect(descriptions.some(d=>/(first\s+(3|three)|\b3\b|\bthree\b)[^.;]*interest\s+request/i.test(d))).toBe(true);
expect(descriptions.some(d=>/₹\s?\d|\bRs\.?\s?\d/i.test(d))).toBe(false);
expect(descriptions.some(d=>/pricing\s+page|\/pricing/i.test(d))).toBe(true);expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBeTruthy();await page.screenshot({path:`${out}/${lang}-${width}-${role}.png`});await page.getByRole('button',{name:lang==='te'?'Show in English':'తెలుగులో చూపించండి',exact:true}).click();await expect(page.locator('h1')).toContainText(lang==='en'?'సంబంధాలు':'Matrimony');expect(errors).toEqual([]);});
