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
 await page.evaluate(()=>window.scrollTo(0,400));
 await expect(hint).toHaveCount(0);
 await page.reload();
 await expect(page.getByRole('link',{name:'View in English',exact:true})).toHaveCount(0);
});
