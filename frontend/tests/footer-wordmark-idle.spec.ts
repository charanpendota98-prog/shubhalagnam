import {test,expect,type Page} from './fixtures/api-stub-guard';

const running=(page:Page)=>page.evaluate(()=>document.getAnimations().filter(a=>a.playState==='running').map(a=>(a as CSSAnimation).animationName));
const mock=async(page:Page)=>page.route('**/api/**',r=>r.fulfill({json:{success:true,valid:false,tips:[],items:[],profiles:[],report_categories:[],verify_levels:[]}}));

test('footer brand wordmark is idle (no infinite main-thread animation) until hovered',async({page})=>{
  await page.setViewportSize({width:1280,height:900});await mock(page);
  await page.goto('/');await expect(page.locator('main h1')).toBeVisible();
  const mark=page.locator('.brand-wordmark').first();await expect(mark).toHaveCount(1);
  expect(await running(page)).not.toContain('brandSheen');
  expect(await mark.evaluate(e=>getComputedStyle(e).backgroundPosition)).toMatch(/^110% 0(px|%)$/);
  await mark.scrollIntoViewIfNeeded();await mark.hover();
  await expect.poll(()=>running(page)).toContain('brandSheen');
  await page.mouse.move(0,0);
  await expect.poll(()=>running(page)).not.toContain('brandSheen');
});

test('footer brand wordmark never animates under reduced motion',async({browser})=>{
  const ctx=await browser.newContext({reducedMotion:'reduce',viewport:{width:1280,height:900}});const page=await ctx.newPage();await mock(page);
  await page.goto('/');await expect(page.locator('main h1')).toBeVisible();
  const mark=page.locator('.brand-wordmark').first();await mark.scrollIntoViewIfNeeded();await mark.hover();await page.waitForTimeout(300);
  expect(await running(page)).not.toContain('brandSheen');
  await ctx.close();
});
