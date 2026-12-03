import {test,expect} from '@playwright/test';
// L4: the legacy English hint must stay compact and collapse once the visitor starts scrolling.
for(const width of [390,1280])test(`language hint is compact and collapses on scroll ${width}`,async({page})=>{
 await page.setViewportSize({width,height:844});
 await page.addInitScript(()=>localStorage.setItem('tsap_lang','en'));
 await page.route('**/api/**',r=>r.fulfill({json:{valid:false,items:[],tips:[],profiles:[],rows:[],total:0}}));
 await page.goto('/safety');
 const hint=page.getByRole('complementary',{name:'Language preference'});
 await expect(hint).toBeVisible();
 const box=(await hint.boundingBox())!;
 expect(box.height).toBeLessThanOrEqual(52);
 await expect(page.getByRole('button',{name:'Dismiss language suggestion'})).toBeVisible();
 await page.evaluate(()=>window.scrollTo(0,40));await page.waitForTimeout(150);await expect(hint).toBeVisible();
 const nav=page.locator('.mobile-bottom-nav');
 if(width<1024){await expect(nav).toBeVisible();const nb=(await nav.boundingBox())!;const hb=(await hint.boundingBox())!;expect(hb.y+hb.height).toBeLessThanOrEqual(nb.y);}
 await page.evaluate(()=>window.scrollTo(0,400));
 await expect(hint).toHaveCount(0);
 await page.reload();
 await expect(page.getByRole('link',{name:'View in English',exact:true})).toHaveCount(0);
});
// Restored scroll position: collapsed on mount, no scroll event needed.
test('language hint stays collapsed when the page reloads already scrolled',async({page})=>{
 await page.setViewportSize({width:390,height:600});
 await page.addInitScript(()=>{if(!sessionStorage.getItem('mv-test-seeded')){sessionStorage.setItem('mv-test-seeded','1');localStorage.setItem('tsap_lang','en');}});
 await page.route('**/api/**',r=>r.fulfill({json:{valid:false,items:[],tips:[],profiles:[],rows:[],total:0}}));
 await page.goto('/safety');
 await expect(page.getByRole('link',{name:'View in English',exact:true})).toBeVisible();
 await page.evaluate(()=>window.scrollTo(0,500));
 await page.evaluate(()=>sessionStorage.removeItem('mv-language-hint-dismissed'));
 await page.waitForTimeout(300);
 await page.reload();
 await page.waitForLoadState('networkidle');
 expect(await page.evaluate(()=>window.scrollY)).toBeGreaterThan(80);
 await page.waitForTimeout(500);
 await expect(page.getByRole('link',{name:'View in English',exact:true})).toHaveCount(0);
});
