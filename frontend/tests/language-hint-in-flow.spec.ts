import {test,expect,Page} from '@playwright/test';

/**
 * Language-hint acceptance (review brief, 13:45): the English shortcut must live in the
 * document flow, never cover a control, keep a 44px dismiss target, and disappear on an
 * explicit Telugu choice without a navigation.
 */

type Rect={x:number;y:number;width:number;height:number};
const HINT='aside[aria-label="భాష ఎంపిక"]';
const overlap=(a:Rect,b:Rect)=>a.x<b.x+b.width&&b.x<a.x+a.width&&a.y<b.y+b.height&&b.y<a.y+a.height;
const API='**/api/**';
const empty={valid:false,items:[],tips:[],profiles:[],rows:[],total:0,stories:[],vendors:[]};

/** Seed the stored English preference once per browser session, the way a real visitor keeps it. */
async function visit(page:Page,lang:'en'|'te',path='/'){
  await page.addInitScript((value)=>{try{if(!sessionStorage.getItem('mv-test-seeded')){sessionStorage.setItem('mv-test-seeded','1');localStorage.setItem('tsap_lang',value);}}catch{}},lang);
  await page.route(API,r=>r.fulfill({json:empty}));
  await page.goto(path);
  await page.waitForLoadState('domcontentloaded');
}

async function box(page:Page,selector:string):Promise<Rect|null>{
  const locator=page.locator(selector).first();
  if(await locator.count()===0)return null;
  if(!(await locator.isVisible()))return null;
  return (await locator.boundingBox()) as Rect|null;
}

for(const width of [320,360,390,1440]){
  test(`language hint sits in the flow and covers nothing at ${width}`,async({page})=>{
    await page.setViewportSize({width,height:844});
    await visit(page,'en');
    const hint=page.locator(HINT);
    await expect(hint).toBeVisible();
    // First element inside main, above the page's first section.
    expect(await page.locator(`main > *:first-child ${HINT}`).count()).toBe(1);
    const hintBox=(await hint.boundingBox()) as Rect;
    const targets:Array<[string,Rect|null]>=[
      ['header',await box(page,'header')],
      ['search card',await box(page,'.home-search-card')],
      ['first form control',await box(page,'main input:visible')],
      ['bottom nav',await box(page,'.mobile-bottom-nav')],
    ];
    for(const [name,rect] of targets){
      if(!rect)continue;
      expect(overlap(hintBox,rect),`hint overlaps ${name} at ${width}`).toBe(false);
    }
    // The strip must not change the header's height.
    const headerBefore=await box(page,'header');
    await page.getByRole('button',{name:'భాష సజెషన్‌ను క్లోజ్ చేయండి'}).click();
    await expect(hint).toHaveCount(0);
    const headerAfter=await box(page,'header');
    expect(headerAfter!.height).toBe(headerBefore!.height);
    // Header controls keep their 44px targets.
    if(width<1024){
      const menu=await box(page,'button[aria-label="Menu"]');
      expect(menu,`menu button at ${width}`).not.toBeNull();
      expect(menu!.height).toBeGreaterThanOrEqual(44);
      expect(menu!.width).toBeGreaterThanOrEqual(44);
    }
  });
}

test('language hint does not clip or collide with its dismiss control at 320',async({page})=>{
  await page.setViewportSize({width:320,height:844});
  await visit(page,'en');
  const hint=page.locator(HINT);
  await expect(hint).toBeVisible();
  const link=page.getByRole('link',{name:'View in English',exact:true});
  const dismiss=page.getByRole('button',{name:'భాష సజెషన్‌ను క్లోజ్ చేయండి'});
  const clipped=await link.evaluate((el)=>el.scrollWidth>el.clientWidth+1);
  expect(clipped,'link text is clipped').toBe(false);
  const linkBox=(await link.boundingBox()) as Rect;
  const dismissBox=(await dismiss.boundingBox()) as Rect;
  const hintBox=(await hint.boundingBox()) as Rect;
  expect(overlap(linkBox,dismissBox)).toBe(false);
  expect(dismissBox.height).toBeGreaterThanOrEqual(44);
  expect(dismissBox.width).toBeGreaterThanOrEqual(44);
  expect(dismissBox.x+dismissBox.width).toBeLessThanOrEqual(hintBox.x+hintBox.width+1);
});

test('language hint is reachable by keyboard and does not trap focus',async({page})=>{
  await page.setViewportSize({width:390,height:844});
  await visit(page,'en');
  const link=page.getByRole('link',{name:'View in English',exact:true});
  await expect(link).toBeVisible();
  let reachedLink=false;
  for(let i=0;i<14&&!reachedLink;i++){
    await page.keyboard.press('Tab');
    reachedLink=await link.evaluate((el)=>el===document.activeElement);
  }
  expect(reachedLink,'tabbing never reaches the English link').toBe(true);
  const outline=await link.evaluate((el)=>{const s=getComputedStyle(el);return {width:parseFloat(s.outlineWidth)||0,style:s.outlineStyle,shadow:s.boxShadow};});
  expect(outline.width>0||outline.shadow!=='none','no visible focus ring on the English link').toBe(true);
  await page.keyboard.press('Tab');
  const onDismiss=await page.getByRole('button',{name:'భాష సజెషన్‌ను క్లోజ్ చేయండి'}).evaluate((el)=>el===document.activeElement);
  expect(onDismiss,'Tab from the link does not reach the dismiss control').toBe(true);
  // Focus keeps moving into the page's own controls: nothing is trapped.
  let reachedPage=false;
  for(let i=0;i<24&&!reachedPage;i++){
    await page.keyboard.press('Tab');
    reachedPage=await page.evaluate(()=>Boolean(document.activeElement&&document.activeElement.closest('.home-search-card')));
  }
  expect(reachedPage,'focus never reaches the page controls').toBe(true);
});

test('explicit Telugu choice removes the hint without a navigation, and it stays gone',async({page})=>{
  await page.setViewportSize({width:390,height:844});
  await visit(page,'en');
  const hint=page.locator(HINT);
  await expect(hint).toBeVisible();
  const url=page.url();
  await page.getByRole('button',{name:'తెలుగులో చూపించండి'}).first().click();
  await expect(hint).toHaveCount(0);
  expect(page.url()).toBe(url);
  expect(await page.evaluate(()=>window.scrollY)).toBe(0);
  expect(await page.evaluate(()=>localStorage.getItem('tsap_lang'))).toBe('te');
  await page.reload();
  await page.waitForLoadState('domcontentloaded');
  await expect(page.locator(HINT)).toHaveCount(0);
});

test('dismissing the hint hides it for the session',async({page})=>{
  await page.setViewportSize({width:390,height:844});
  await visit(page,'en');
  await expect(page.locator(HINT)).toBeVisible();
  await page.getByRole('button',{name:'భాష సజెషన్‌ను క్లోజ్ చేయండి'}).click();
  await expect(page.locator(HINT)).toHaveCount(0);
  expect(await page.evaluate(()=>sessionStorage.getItem('mv-language-hint-dismissed'))).toBe('1');
  await page.reload();
  await page.waitForLoadState('domcontentloaded');
  await expect(page.getByRole('link',{name:'View in English',exact:true})).toHaveCount(0);
});

test('the hint never appears for a Telugu-preferring visitor or on an English route',async({page})=>{
  await page.setViewportSize({width:390,height:844});
  await visit(page,'te');
  await expect(page.getByRole('link',{name:'View in English',exact:true})).toHaveCount(0);
  await page.context().clearCookies();
  const english=await page.context().newPage();
  await english.setViewportSize({width:390,height:844});
  await visit(english,'en','/en');
  await expect(english.getByRole('link',{name:'View in English',exact:true})).toHaveCount(0);
  await english.close();
});
