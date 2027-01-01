import {localeHref} from "./locale-href";
import {test,expect} from './fixtures/api-stub-guard';import fs from 'node:fs';
const out='artifacts/community-landing-copy';fs.mkdirSync(out,{recursive:true});
for(const lang of ['en','te'])for(const width of [320,1280])for(const role of ['bride','groom'])test(`community copy ${lang} ${width} ${role}`,async({page})=>{await page.setViewportSize({width,height:1000});await page.addInitScript(l=>localStorage.setItem('tsap_lang',l),lang);const errors:string[]=[];page.on('pageerror',e=>errors.push(e.message));await page.route('**/api/**',r=>r.fulfill({json:{success:true,items:[],links:[]}}));await page.goto(localeHref(`/castes/brahmin-${role}`,lang));await expect(page.locator('h1')).toContainText(lang==='te'?(role==='bride'?'వధువు సంబంధాలు':'వరుడు సంబంధాలు'):`${role==='bride'?'Bride':'Groom'} Matrimony`);await expect(page.getByRole('navigation',{name:lang==='te'?'బ్రెడ్‌క్రంబ్':'Breadcrumb',exact:true})).toHaveCount(1);await expect(page.locator('main nav')).toHaveCount(1);await expect(page.getByRole('link',{name:lang==='te'?'ప్లాన్లు చూడండి →':'See plans →',exact:true})).toHaveAttribute('href',localeHref("/pricing",lang));// The money-truth change removed the price claim from the caste meta description, so this
// guard now proves what the page says instead: the free-request offer, and no price figure.
// The server HTML carries one description meta; a second node appears at hydration, so wait
// for the route's own description to be final before reading, then hold it to the claim,
// the absence of a price figure, and the pricing disclosure.
// The offer is stated in the page's own language, so the locator and the pattern each accept
// either language. A guard that greps only the Latin phrasing measures the language the claim is
// written in, not the claim, and it fires on every page that is properly localised. Both arms
// still require the NUMBER next to the offer word in the same sentence, so a page that says
// nothing about three free requests fails either way.
const OFFER=/(first\s+(3|three)|\b3\b|\bthree\b|మొదటి\s*3)[^.;]*?(interest\s+requests?|ఆసక్తి\s*రిక్వెస్ట్)/i;
const descriptionContents=()=>page.locator('meta[name="description"]').evaluateAll(ns=>ns.map(n=>n.getAttribute('content')||''));
await expect.poll(async()=>(await descriptionContents()).some(d=>OFFER.test(d)),{message:'a description meta states the free-request offer in the page own language'}).toBe(true);
// Exactly one description meta, counted after the page has settled. A retrying count would
// pass on the first poll, before the hydration write lands, so this reads once after the same
// two-second settle the before/after measurement used: two nodes is the duplicate that #400
// removed, and its return has to fail here rather than ride along as an extra node.
await page.waitForTimeout(2000);
expect(await page.locator('meta[name="description"]').count(),'exactly one description meta after the page settles').toBe(1);
const descriptions=await page.locator('meta[name="description"]').evaluateAll(ns=>ns.map(n=>n.getAttribute('content')||''));
expect(descriptions.some(d=>/₹\s?\d|\bRs\.?\s?\d/i.test(d))).toBe(false);
expect(descriptions.some(d=>/pricing\s+page|\/pricing/i.test(d))).toBe(true);expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBeTruthy();await page.screenshot({path:`${out}/${lang}-${width}-${role}.png`});await page.getByRole('button',{name:lang==='te'?'Show in English':'తెలుగులో చూపించండి',exact:true}).click();await expect(page.locator('h1')).toContainText(lang==='en'?'సంబంధాలు':'Matrimony');expect(errors).toEqual([]);});
