import {localeHref} from "./locale-href";
import {test,expect} from '@playwright/test';
import fs from 'node:fs';
for(const lang of ['en','te'])for(const authenticated of [false,true])test(`header non-overlap ${lang} ${authenticated?'member':'guest'}`,async({page})=>{
 fs.mkdirSync('artifacts/header-fit',{recursive:true});await page.addInitScript(l=>localStorage.setItem('tsap_lang',l),lang);
 await page.route('**/api/**',r=>r.fulfill({json:new URL(r.request().url()).pathname==='/api/auth/verify'?{valid:authenticated,tsap_id:authenticated?'LONG_MEMBER1234567890123':''}:{success:true,rows:[],profiles:[],total:0,searches:[],saved:[]}}));
 for(const width of [320,390,640,768,1024,1279,1280,1365,1366,1440,1536]){
  await page.setViewportSize({width,height:900});await page.goto(localeHref('/matches',lang),{waitUntil:'networkidle'});
  const header=page.locator('header.brand-header'),nav=header.getByRole('navigation'),details=header.locator('details.header-menu-disclosure'),menu=details.locator('summary[aria-controls="mobile-menu"]');
  const geometry=await header.evaluate(h=>{const brand=h.querySelector('a.header-home')!,word=brand.querySelector('.brand-name')!,last=brand.querySelector('.brand-name-accent')!;const b=brand.getBoundingClientRect(),w=word.getBoundingClientRect(),l=last.getBoundingClientRect();const siblings=Array.from(brand.parentElement!.children).filter(e=>e!==brand&&getComputedStyle(e).display!=='none').map(e=>e.getBoundingClientRect().left);return{brandRight:b.right,wordRight:w.right,paintRight:l.right,nextLeft:Math.min(...siblings),overflow:document.documentElement.scrollWidth>innerWidth}});
  expect(geometry.wordRight,`word ${width}`).toBeLessThanOrEqual(geometry.nextLeft);expect(geometry.paintRight,`paint ${width}`).toBeLessThanOrEqual(geometry.nextLeft);expect(geometry.overflow).toBeFalsy();
  if(width<1366){await expect(nav).toBeHidden();await expect(menu).toBeVisible();const target=await menu.boundingBox();expect(target!.width).toBeGreaterThanOrEqual(44);expect(target!.height).toBeGreaterThanOrEqual(44);await menu.click();await expect(details).toHaveJSProperty('open',true);await expect(page.locator('#mobile-menu')).toBeVisible();await menu.click();await expect(details).toHaveJSProperty('open',false);await expect(page.locator('#mobile-menu')).toBeHidden()}else{await expect(nav).toBeVisible();await expect(menu).toBeHidden()}
  if(!authenticated){const pill=header.locator('.header-login-pill');if(width>=1024)await expect(pill,`login pill visible at ${width}`).toBeVisible();else await expect(pill,`login pill hidden at ${width}`).toBeHidden()}

  /* The tap-target and type floor, asserted on every control the bar shows.
     Written as a box measurement rather than a hit-pad check because the pads
     that used to stand in for targets were clipped by .lang-toggle's
     overflow:hidden, so the box is the only thing that was ever hittable. */
  const controls=await header.evaluate(h=>[...h.querySelectorAll('a,button,summary')].filter(e=>{const r=e.getBoundingClientRect();const cs=getComputedStyle(e);return r.width>0&&r.height>0&&cs.visibility!=='hidden'&&cs.display!=='none'}).map(e=>{const r=e.getBoundingClientRect();const cs=getComputedStyle(e);return{t:((e.textContent||'').trim()||e.getAttribute('aria-label')||e.tagName).replace(/\s+/g,' ').slice(0,24),w:Math.round(r.width),h:Math.round(r.height),fs:parseFloat(cs.fontSize),mw:parseFloat(cs.minWidth),declaresMinW:/\bmin-w-/.test((e.className||'').toString())}}));
  for(const c of controls){
   /* A control that declares a min-w-* utility must actually get one. A global
      reset in globals.css sets `min-width: 0` on every element, which defeats
      every min-w-* utility in the stylesheet: the logout button carried min-w-11
      and rendered 12px wide at 640 and above, for as long as it existed, because
      nothing measured the computed min-width. This assertion is the cheap guard
      for that class of defect - the next min-w-* anybody writes goes red here
      instead of silently shrinking. */
   if(c.declaresMinW)expect(c.mw,`${c.t} declares a min-w-* utility but computes min-width ${c.mw}px ${lang} ${authenticated?'member':'guest'} ${width}`).toBeGreaterThan(0);
   expect(c.w,`${c.t} width ${lang} ${authenticated?'member':'guest'} ${width}`).toBeGreaterThanOrEqual(44);expect(c.h,`${c.t} height ${lang} ${authenticated?'member':'guest'} ${width}`).toBeGreaterThanOrEqual(44);expect(c.fs,`${c.t} font ${lang} ${authenticated?'member':'guest'} ${width}`).toBeGreaterThanOrEqual(12)}
  /* The loop above only measures what is visible, which means a control inside
     a closed menu is skipped - and a menu closed by animation can leave that
     control hit-testable while invisible (it did: 26px at 320, both locales,
     both session states). So the closed menu is asserted here to hold nothing
     hittable, and the account/login link inside it is asserted to be 44px when
     the menu is OPEN. Without both, a fix that merely hides the control would
     turn this test green without making anything bigger. */
  if(width<1366){
   await menu.click();await expect(details).toHaveJSProperty('open',true);
   const inMenu=await header.evaluate(h=>{const a=[...h.querySelectorAll('#mobile-menu a, #mobile-menu button')].filter(e=>{const r=e.getBoundingClientRect();const cs=getComputedStyle(e);return r.width>0&&r.height>0&&cs.visibility!=='hidden'&&cs.display!=='none'}).map(e=>{const r=e.getBoundingClientRect();return{t:((e.textContent||'').trim()||e.tagName).replace(/\s+/g,' ').slice(0,24),w:Math.round(r.width),h:Math.round(r.height),fs:parseFloat(getComputedStyle(e).fontSize)}});return a;});
   for(const c of inMenu){expect(c.w,`menu ${c.t} width ${lang} ${authenticated?'member':'guest'} ${width}`).toBeGreaterThanOrEqual(44);expect(c.h,`menu ${c.t} height ${lang} ${authenticated?'member':'guest'} ${width}`).toBeGreaterThanOrEqual(44);expect(c.fs,`menu ${c.t} font ${lang} ${authenticated?'member':'guest'} ${width}`).toBeGreaterThanOrEqual(12)}
   const box=await page.evaluate(()=>{const a=[...document.querySelectorAll('#mobile-menu a, #mobile-menu button')].find(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0});if(!a)return null;const r=a.getBoundingClientRect();return{x:Math.round(r.x+r.width/2),y:Math.round(r.y+r.height/2)};});
   await menu.click();await expect(details).toHaveJSProperty('open',false);
   if(box){
    /* The failure has to name the node, not only the URL. The red this replaced
       said a tap had navigated and could not say what was under the point, so
       the first question - is it the closed panel, the header or the page - had
       to be answered by rebuilding the page somewhere else. `hit` is already
       computed here; this only widens it with the href and the ancestor chain
       and prints it in the message. No assertion, threshold or tap changed. */
    const hit=await page.evaluate(({x,y})=>{const e=document.elementFromPoint(x,y);if(!e)return null;const chain=[];for(let n=e;n&&chain.length<6;n=n.parentElement)chain.push(n.tagName.toLowerCase()+(n.id?'#'+n.id:'')+(typeof n.className==='string'&&n.className.trim()?'.'+n.className.trim().split(/\s+/).join('.'):''));return{tag:e.tagName,cls:(e.className||'').toString(),href:e.getAttribute('href'),insideMenu:!!e.closest('#mobile-menu'),chain:chain.join(' < ')};},box);
    expect(hit?.insideMenu,`closed menu still hit-testable at ${box.x},${box.y} ${lang} ${authenticated?'member':'guest'} ${width}`).toBeFalsy();
    const under=hit?`${hit.tag}${hit.href?` href=${hit.href}`:''} via ${hit.chain}`:'nothing hit-testable';
    const before=page.url();await page.mouse.click(box.x,box.y);await page.waitForTimeout(200);expect(page.url(),`tap through a closed menu ${lang} ${authenticated?'member':'guest'} ${width} at ${box.x},${box.y}; under the point: ${under}`).toBe(before);
   }
  }
  /* The rail must not run into the actions group. nav.scrollWidth is not the
     measurement: it counts the absolutely positioned dropdown panels, which
     sit outside the visible row, so it read 73px of "overflow" on a rail that
     was painting nothing outside itself. The real property is the gap between
     the last visible rail item and the actions group. */
  const railGap=await header.evaluate(h=>{const n=h.querySelector('nav[aria-label]'),a=h.querySelector('.header-actions');
    if(!n||getComputedStyle(n).display==='none'||!a)return null;
    const last=Math.max(...[...n.children].map(e=>e.getBoundingClientRect().right));
    return a.getBoundingClientRect().left-last;});
  if(railGap!==null)expect(railGap,`rail gap ${lang} ${width}`).toBeGreaterThanOrEqual(0);
  if([320,1280,1366].includes(width))await page.screenshot({path:`artifacts/header-fit/${lang}-${authenticated?'member':'guest'}-${width}.png`});
 }
});
