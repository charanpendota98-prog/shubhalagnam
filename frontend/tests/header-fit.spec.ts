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
  if(!authenticated){const pill=header.locator('.header-login-pill');if(width>=1024)await expect(pill,`login pill visible at ${width}`).toBeVisible();else await expect(pill,`login pill hidden at ${width}`).toBeHidden()}
  if([320,1280,1366].includes(width))await page.screenshot({path:`artifacts/header-fit/${lang}-${authenticated?'member':'guest'}-${width}.png`});
 }
});

/**
 * The header and the faith switcher at the reader's text size.
 *
 * Everything above runs at the browser's default text size, and that is the gap
 * this block closes: at 200 percent the header and the story page fail in ways
 * no default-size assertion can see. Measured on live d0dce131 at 390, root font
 * 32px, before the fix: on /castes in both locales the brand link is 0px wide and
 * the menu button runs past the right edge, and on the Telugu home page the faith
 * switcher's third option sits 45.1px past the viewport while section.cs-mv-story
 * clips it, so a Christian visitor cannot select their tradition from the first
 * page they see.
 *
 * The assertions are the three numbers that were measured on live, not a
 * screenshot, because a screenshot cannot be compared across builds: the brand's
 * painted width is above zero, the menu button's right edge is inside
 * innerWidth, and the faith switcher's third option is inside the viewport.
 *
 * /castes is the route that shows the header defect because it carries a
 * help-chat pill the home page does not; both routes are measured at 390 and 320
 * in both locales, because a fix that holds at one width and one locale is not
 * the fix that was measured.
 *
 * This block is meant to FAIL on the commit before the fix and pass on it. If it
 * passes on both, it is describing something the app already does and the
 * numbers above are wrong.
 */

/** Root font at 200%, applied before the app boots, the same thing a text-only
 *  setting does - the same helper shape as the bottom-nav spec, which is the
 *  other place the reader's text size is the layout under test. */
const rootFont200 = () => {
  const apply = () => {
    if (document.documentElement) document.documentElement.style.setProperty("font-size", "32px", "important");
  };
  apply();
  document.addEventListener("DOMContentLoaded", apply);
  setTimeout(apply, 0);
  setTimeout(apply, 200);
};

for (const lang of ["te", "en"] as const) {
  test(`header and faith switcher fit at 200 percent text ${lang}`, async ({ page }) => {
    await page.addInitScript(rootFont200);
    await page.route("**/api/**", (r) =>
      r.fulfill({
        json:
          new URL(r.request().url()).pathname === "/api/auth/verify"
            ? { valid: false, tsap_id: "" }
            : { success: true, rows: [], profiles: [], total: 0, searches: [], saved: [] },
      }),
    );
    for (const [path, width] of [["/castes", 390], ["/castes", 320], ["/", 390], ["/", 320]] as const) {
      const url = localeHref(path, lang);
      const where = `${url} at ${width}`;
      await page.setViewportSize({ width, height: 844 });
      await page.goto(url, { waitUntil: "networkidle" });
      const m = await page.evaluate(() => {
        const header = document.querySelector("header.brand-header");
        const brand = header?.querySelector("a.header-home") ?? null;
        const menu = header?.querySelector('summary[aria-controls="mobile-menu"]') ?? null;
        const faiths = Array.from(document.querySelectorAll(".cs-faiths .cs-faith"));
        const last = faiths.length ? faiths[faiths.length - 1] : null;
        const box = (e: Element | null) => (e ? e.getBoundingClientRect() : null);
        const b = box(brand), n = box(menu), f = box(last);
        return {
          rootFont: getComputedStyle(document.documentElement).fontSize,
          innerWidth: window.innerWidth,
          brandWidth: b ? Math.round(b.width * 10) / 10 : null,
          menuRight: n ? Math.round(n.right * 10) / 10 : null,
          menuPainted: !!(n && n.width > 0 && n.height > 0),
          faithCount: faiths.length,
          faithRight: f ? Math.round(f.right * 10) / 10 : null,
          faithLabel: last ? (last.textContent || "").trim().slice(0, 20) : null,
        };
      });
      expect(m.rootFont, `root font is 200% before measuring, ${where}`).toBe("32px");
      expect(m.brandWidth, `brand painted width is above zero at 200% text, ${where}`).toBeGreaterThan(0);
      expect(m.menuPainted, `menu control is painted at 200% text, ${where}`).toBe(true);
      expect(m.menuRight, `menu button right edge is inside innerWidth at 200% text, ${where}`).toBeLessThanOrEqual(m.innerWidth);
      if (path === "/") {
        expect(m.faithCount, `faith switcher has three options, ${where}`).toBe(3);
        expect(m.faithRight, `faith switcher's third option (${m.faithLabel}) is inside the viewport at 200% text, ${where}`).toBeLessThanOrEqual(m.innerWidth);
      }
    }
  });
}
