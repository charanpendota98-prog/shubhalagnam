import {test,expect,Page} from '@playwright/test';

/**
 * L4: the legacy English hint stays compact and, being in the document flow, scrolls out of
 * view with the page instead of collapsing its own space mid-scroll. It is cleared by the
 * visitor's own dismiss control or by an explicit Telugu choice, never by scrolling.
 */

const HINT='aside[aria-label="భాష ఎంపిక"]';
const API='**/api/**';
const empty={valid:false,items:[],tips:[],profiles:[],rows:[],total:0};

async function openSafety(page:Page,lang:'en'|'te'){
  await page.addInitScript((value)=>{try{if(!sessionStorage.getItem('mv-test-seeded')){sessionStorage.setItem('mv-test-seeded','1');localStorage.setItem('tsap_lang',value);}}catch{}},lang);
  await page.route(API,r=>r.fulfill({json:empty}));
  await page.goto('/safety');
  await page.waitForLoadState('domcontentloaded');
}

for(const width of [390,1280]){
  test(`language hint is compact and scrolls out of view without collapsing the page ${width}`,async({page})=>{
    await page.setViewportSize({width,height:844});
    await openSafety(page,'en');
    const hint=page.locator(HINT);
    const link=page.getByRole('link',{name:'View in English',exact:true});
    await expect(hint).toBeVisible();
    const box=(await hint.boundingBox())!;
    expect(box.height).toBeLessThanOrEqual(52);
    await expect(page.getByRole('button',{name:'భాష సజెషన్‌ను క్లోజ్ చేయండి'})).toBeVisible();
    // Small scrolls leave it on screen: nothing hides it but the visitor.
    await page.evaluate(()=>window.scrollTo(0,40));
    await page.waitForTimeout(150);
    await expect(hint).toBeVisible();
    const nav=page.locator('.mobile-bottom-nav');
    if(width<1024){
      await expect(nav).toBeVisible();
      const nb=(await nav.boundingBox())!;
      const hb=(await hint.boundingBox())!;
      expect(hb.y+hb.height).toBeLessThanOrEqual(nb.y);
    }
    const documentBefore=await page.evaluate(()=>document.documentElement.scrollHeight);
    // Scrolling further takes it off screen, and the document keeps its height: no collapse.
    await page.evaluate(()=>window.scrollTo(0,400));
    await page.waitForTimeout(250);
    const scrolled=(await hint.boundingBox())!;
    expect(scrolled.y+scrolled.height).toBeLessThanOrEqual(0);
    expect(await page.evaluate(()=>document.documentElement.scrollHeight)).toBe(documentBefore);
    await expect(link).toHaveCount(1);
    expect(await page.evaluate(()=>sessionStorage.getItem('mv-language-hint-dismissed'))).toBeNull();
    // Back at the top it is still there, un-dismissed by the scroll.
    await page.evaluate(()=>window.scrollTo(0,0));
    await page.waitForTimeout(150);
    await expect(hint).toBeVisible();
  });
}

test('dismissing the language hint clears it for the session',async({page})=>{
  await page.setViewportSize({width:390,height:844});
  await openSafety(page,'en');
  await expect(page.locator(HINT)).toBeVisible();
  await page.getByRole('button',{name:'భాష సజెషన్‌ను క్లోజ్ చేయండి'}).click();
  await expect(page.getByRole('link',{name:'View in English',exact:true})).toHaveCount(0);
  expect(await page.evaluate(()=>sessionStorage.getItem('mv-language-hint-dismissed'))).toBe('1');
  await page.reload();
  await expect(page.getByRole('link',{name:'View in English',exact:true})).toHaveCount(0);
});

test('an explicit Telugu choice clears the language hint without a navigation',async({page})=>{
  await page.setViewportSize({width:390,height:844});
  await openSafety(page,'en');
  await expect(page.locator(HINT)).toBeVisible();
  const url=page.url();
  await page.getByRole('button',{name:'తెలుగులో చూపించండి'}).first().click();
  await expect(page.getByRole('link',{name:'View in English',exact:true})).toHaveCount(0);
  expect(page.url()).toBe(url);
  expect(await page.evaluate(()=>localStorage.getItem('tsap_lang'))).toBe('te');
  await page.reload();
  await expect(page.getByRole('link',{name:'View in English',exact:true})).toHaveCount(0);
});
