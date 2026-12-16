import {localeHref} from "./locale-href";
import{test,expect}from'@playwright/test';import fs from'node:fs';test.setTimeout(30000);fs.mkdirSync('artifacts/match-filter-career',{recursive:true});
for(const lang of['en','te'])for(const width of[320,390,430])for(const height of[640,900])test(`filter panels readable ${lang} ${width}x${height}`,async({page})=>{
 await page.setViewportSize({width,height});await page.addInitScript(l=>localStorage.setItem('tsap_lang',l),lang);await page.route('**/api/**',r=>r.fulfill({json:{success:true,profiles:[],items:[],total:0}}));// It used to expect the Astrology tab on a first load with no religion chosen; the
 // page now offers astrology only for a Hindu religion (FLT-05), so the fixture states
 // the religion in the address bar - the page reads its filters from the URL and
 // normalises them back into it - instead of driving a control inside a collapsed
 // sheet. Both directions are asserted at the end: present for Hindu, absent otherwise.
 // The filter panel renders only after the session probe has answered, so the fixture
 // answers it as a member instead of leaving the page waiting on the probe.
 await page.route('**/api/auth/verify',r=>r.fulfill({json:{valid:true,tsap_id:'SYN-CAREER'}}));
 await page.goto(localeHref('/matches',lang)+'?religion=Hindu');await page.getByRole('button',{name:lang==='te'?/^ఫిల్టర్లు( \d+)?$/:/^Filters( \d+)?$/}).click();const close=page.getByRole('button',{name:lang==='te'?'ఫిల్టర్ ప్యానెల్ క్లోజ్ చేయండి':'Close filter panel',exact:true});
 for(const name of lang==='te'?['ప్రాథమిక','కులం','స్థలం','ఉద్యోగం','జ్యోతిషం']:['Basics','Community','Place','Career','Astrology']){const tab=page.getByRole('button',{name,exact:true});await tab.click();const bounds=await tab.boundingBox();const parent=await tab.locator('..').boundingBox();expect(parent!.height).toBeGreaterThanOrEqual(44);expect(bounds!.y+bounds!.height).toBeLessThanOrEqual(parent!.y+parent!.height+1);await expect(close).toBeInViewport();const apply=page.getByRole('button',{name:/Apply filters|ఫిల్టర్లు వర్తింపజేయండి/});await expect(apply).toBeInViewport();}
 await page.getByRole('button',{name:lang==='te'?'ఉద్యోగం':'Career',exact:true}).click();const doctor=page.getByRole('checkbox',{name:lang==='te'?'డాక్టర్ / వైద్యరంగం (Healthcare)':'Doctor / Healthcare / Medical',exact:true});await doctor.check();await expect(doctor).toBeChecked();const labels=doctor.locator('..').locator('..').locator('label');const shape=await labels.locator('span').evaluateAll(els=>els.map(e=>({text:e.textContent,scroll:e.scrollWidth,client:e.clientWidth,style:getComputedStyle(e).textOverflow})));for(const s of shape){expect(s.scroll,s.text||'').toBeLessThanOrEqual(s.client+1);expect(s.style).not.toBe('ellipsis')}
 await page.screenshot({path:`artifacts/match-filter-career/${lang}-${width}-${height}.png`});expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBeTruthy();await close.click();await page.getByRole('button',{name:lang==='te'?/^ఫిల్టర్లు( \d+)?$/:/^Filters( \d+)?$/}).click();await page.getByRole('button',{name:lang==='te'?'ఉద్యోగం':'Career',exact:true}).click();await expect(doctor).toBeChecked();await page.getByRole('button',{name:lang==='te'?'రీసెట్ చేయండి':'Reset',exact:true}).click();await expect(doctor).not.toBeChecked();
 // The rule in both directions: a Hindu search offers astrology, another religion's
 // search does not. Read from the page, with the religion coming from the URL.
 await close.click();await page.goto(localeHref('/matches',lang)+'?religion=Muslim');await page.getByRole('button',{name:lang==='te'?/^ఫిల్టర్లు( \d+)?$/:/^Filters( \d+)?$/}).click();await expect(page.getByRole('button',{name:lang==='te'?'జ్యోతిషం':'Astrology',exact:true})).toHaveCount(0);
});
