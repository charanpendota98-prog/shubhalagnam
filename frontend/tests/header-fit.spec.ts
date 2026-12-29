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
  if(width<1366){await expect(nav).toBeHidden();await expect(menu).toBeVisible();const target=await menu.boundingBox();expect(target!.width).toBeGreaterThanOrEqual(44);expect(target!.height).toBeGreaterThanOrEqual(44);await menu.click();await expect(details).toHaveJSProperty('open',true);await expect(page.locator('#mobile-menu')).toBeVisible();
   /* Everything a thumb can hit inside the open drawer, not only the bar: the
      drawer's own language toggle is a different control from the header's, and
      the same clipped hit pad made it 23px tall too. Asserting the whole
      drawer rather than the toggle alone is what stops the next control added
      here from arriving under-sized. */
   const drawerSmall=await header.evaluate(h=>[...h.querySelectorAll('#mobile-menu a, #mobile-menu button, #mobile-menu summary')].filter(e=>{const r=e.getBoundingClientRect();const cs=getComputedStyle(e);return r.width>0&&r.height>0&&cs.visibility!=='hidden'&&cs.display!=='none'}).map(e=>{const r=e.getBoundingClientRect();return{t:((e.textContent||'').trim()||e.getAttribute('aria-label')||e.tagName).replace(/\s+/g,' ').slice(0,20),w:Math.round(r.width),h:Math.round(r.height)}}).filter(c=>c.w<44||c.h<44));
   expect(drawerSmall,`drawer controls under 44px ${lang} ${authenticated?'member':'guest'} ${width}`).toEqual([]);
   await menu.click();await expect(details).toHaveJSProperty('open',false);await expect(page.locator('#mobile-menu')).toBeHidden()}else{await expect(nav).toBeVisible();await expect(menu).toBeHidden()}
  /* Both halves of the language switch are controls a thumb has to hit, and
     neither was measured anywhere: the bar's 44px floor was asserted on the
     menu button only. They were 42x23 at 360 and 390 and 50x23 at 1280 until
     this assertion existed, because the hit pad that was meant to widen them is
     clipped by the pill's overflow:hidden. */
  /* What a finger HITS, not what the element's box says. boundingBox read 45x44
     on a control whose tappable area was 45x42, because the pill's overflow
     clips the button at its padding box and the 1px borders take the other two
     pixels. So the box is probed outward from the centre with
     elementFromPoint until the point stops belonging to the button. */
  const langTargets=await header.evaluate(h=>{
    const visible=(e:Element)=>{const r=e.getBoundingClientRect();const cs=getComputedStyle(e);return r.width>0&&r.height>0&&cs.visibility!=='hidden'&&cs.display!=='none'};
    /* The drawer holds a second toggle; the bar's is the one in the row, and the
       drawer's is measured with the drawer open by the drawer assertion below. */
    return [...h.querySelectorAll('.lang-toggle button')].filter(b=>!b.closest('#mobile-menu')).filter(visible).map(el=>{
      const r=el.getBoundingClientRect();
      const cx=Math.round(r.x+r.width/2),cy=Math.round(r.y+r.height/2);
      const owns=(x:number,y:number)=>{const e=document.elementFromPoint(x,y);return !!(e&&(e===el||el.contains(e)))};
      let top=cy,bottom=cy,left=cx,right=cx;
      while(top>0&&owns(cx,top-1))top-=1;
      while(bottom<innerHeight-1&&owns(cx,bottom+1))bottom+=1;
      while(left>0&&owns(left-1,cy))left-=1;
      while(right<innerWidth-1&&owns(right+1,cy))right+=1;
      return {t:((el.textContent||'').trim()||el.tagName).slice(0,12),painted:[Math.round(r.width),Math.round(r.height)],hit:[right-left+1,bottom-top+1]};
    });
  });
  expect(langTargets.length,`visible language targets ${width}`).toBe(2);
  for(const c of langTargets){expect(c.hit[0],`language target width ${c.t} ${width}`).toBeGreaterThanOrEqual(44);expect(c.hit[1],`language target height ${c.t} ${width}`).toBeGreaterThanOrEqual(44)}
  /* A CONTROL THAT DECLARES min-w-* IS MEASURED AT LEAST THAT WIDE.
     Every assertion above looks at a control's size; none compares it with the minimum the
     control's own className asks for. That is why a logout control carrying min-w-11 passed
     a test that was looking straight at it while rendering 12px: the global `min-width: 0`
     reset was beating every min-w-* utility on specificity, before #700 wrapped globals.css
     in @layer base. #700 fixed that instance; this is what makes the next one go red.
     Same loop, same widths, same page, same boundingBox measurement - no new spec.
     min-w-11 / min-h-11 are 44px on Tailwind's 4px scale, min-w-[Npx] is N, min-w-0 is 0;
     anything non-numeric (min-w-full, min-w-fit) is skipped rather than guessed at. */
  const declaredMin=await header.evaluate(h=>{
    const value=(raw:string):number|null=>{const arb=raw.match(/^\[(\d+(?:\.\d+)?)px\]$/);if(arb)return Number(arb[1]);if(raw==='0')return 0;const n=Number(raw);return Number.isFinite(n)?n*4:null};
    const parse=(cls:string)=>{let w=0,h=0;for(const token of cls.split(/\s+/)){const mw=token.match(/^min-w-(.+)$/),mh=token.match(/^min-h-(.+)$/);if(mw){const v=value(mw[1]);if(v!==null)w=Math.max(w,v)}if(mh){const v=value(mh[1]);if(v!==null)h=Math.max(h,v)}}return{w,h}};
    const visible=(e:Element)=>{const r=e.getBoundingClientRect();const cs=getComputedStyle(e);return r.width>0&&r.height>0&&cs.visibility!=='hidden'&&cs.display!=='none'};
    return [...h.querySelectorAll('a,button,summary,input,select,textarea')].filter(visible).map(el=>{const want=parse(el.className||'');const r=el.getBoundingClientRect();return{t:((el.textContent||'').trim()||el.getAttribute('aria-label')||el.tagName).replace(/\s+/g,' ').slice(0,20),want,got:[Math.round(r.width*10)/10,Math.round(r.height*10)/10]}}).filter(c=>c.want.w>0||c.want.h>0);
  });
  for(const c of declaredMin){
    if(c.want.w>0)expect(c.got[0],`${c.t} declares min-w ${c.want.w}px but measures ${c.got[0]}px ${lang} ${authenticated?'member':'guest'} ${width}`).toBeGreaterThanOrEqual(c.want.w-0.5);
    if(c.want.h>0)expect(c.got[1],`${c.t} declares min-h ${c.want.h}px but measures ${c.got[1]}px ${lang} ${authenticated?'member':'guest'} ${width}`).toBeGreaterThanOrEqual(c.want.h-0.5);
  }
  if(!authenticated){const pill=header.locator('.header-login-pill');if(width>=1024)await expect(pill,`login pill visible at ${width}`).toBeVisible();else await expect(pill,`login pill hidden at ${width}`).toBeHidden()}
  if([320,1280,1366].includes(width))await page.screenshot({path:`artifacts/header-fit/${lang}-${authenticated?'member':'guest'}-${width}.png`});
 }
});
