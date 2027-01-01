import {localeHref} from "./locale-href";
import {test,expect} from './fixtures/api-stub-guard';

/* The brand name has to be on screen, above the fold, in the page's own script, and
   exactly once - the phone eyebrow above the h1 below 768, the editorial eyebrow from
   768 up. Both halves are asserted because the failure that matters is silent: a CSS
   change hides one line, the other does not appear, and the page still looks finished
   with no name on it anywhere near the hero.

   Measured before this assertion existed: at 390 the name was first visible at y=1777
   on the Telugu home and y=1910 on the English one, below an 844 fold, in the footer.
   The 768-1023 case is the one that had no test at all - it rested on the editorial
   eyebrow being visible, which nothing guarded. */
const NAME={te:"మన వివాహ",en:"mana vivaha"};
const FOLD=844;

for(const lang of ["te","en"] as const)for(const width of [360,390,768,1023,1024,1280])test(`home brand name above the fold ${lang} ${width}`,async({page})=>{
  await page.addInitScript(l=>localStorage.setItem('tsap_lang',l),lang);
  await page.setViewportSize({width,height:FOLD});
  await page.goto(localeHref('/',lang),{waitUntil:'networkidle'});
  const found=await page.evaluate(()=>{
    const read=(sel:string)=>{const el=document.querySelector(sel);if(!el)return null;const r=el.getBoundingClientRect();const cs=getComputedStyle(el);
      const visible=r.width>0&&r.height>0&&cs.display!=='none'&&cs.visibility!=='hidden'&&parseFloat(cs.opacity)>0.05;
      return{visible,y:Math.round(r.top+scrollY),text:(el.textContent||'').replace(/\s+/g,' ').trim()}};
    return{phone:read('.wedding-editorial__brand-eyebrow'),desk:read('.wedding-editorial__intro > .wedding-eyebrow')};
  });
  const phoneWidth=width<768;
  const shown=phoneWidth?found.phone:found.desk, hidden=phoneWidth?found.desk:found.phone;
  expect(shown,`${lang} ${width}: the brand line this width uses is not in the page`).not.toBeNull();
  expect(shown!.visible,`${lang} ${width}: the brand line is hidden`).toBe(true);
  expect(shown!.y,`${lang} ${width}: the brand line sits below the ${FOLD}px fold`).toBeLessThan(FOLD);
  expect(shown!.text.toLowerCase(),`${lang} ${width}: wrong name or wrong script`).toContain(NAME[lang]);
  expect(hidden,`${lang} ${width}: the other brand line is not in the page`).not.toBeNull();
  expect(hidden!.visible,`${lang} ${width}: both brand lines are visible at once`).toBe(false);
});
