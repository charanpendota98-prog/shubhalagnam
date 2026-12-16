import {localeHref} from "./locale-href";
import {test,expect} from '@playwright/test';

/**
 * Conditional vendor-directory discovery.
 *
 * The directory is real but empty, so its hubs are reachable and out of
 * discovery until the first listing is published. The switch is the published
 * listing itself, not a manual toggle: it has to flip inside one page session in
 * both directions, and business onboarding must never disappear with it.
 */
type Scenario={active:number};

async function mockApi(page:import('@playwright/test').Page,scenario:Scenario){
  await page.route('**/api/**',(r)=>{
    const url=new URL(r.request().url());
    if(url.pathname==='/api/vendors/stats')
      return r.fulfill({json:{success:true,total:scenario.active,active:scenario.active,pending:0}});
    if(url.pathname==='/api/vendors')
      return r.fulfill({json:{success:true,total:scenario.active,vendors:scenario.active>0?[{
        id:'MVV-TEST0001',business_name:'Sri Lakshmi Catering',category:'catering',
        category_en:'Catering',category_te:'విందు భోజనం',city:'Hyderabad',
        about:'Test listing used to prove the discovery rule.',package:'V_STANDARD'}]:[]}});
    return r.fulfill({json:{success:true,rows:[],profiles:[],items:[],links:[],total:0}});
  });
}

for(const lang of['te','en']){
  test(`directory discovery follows the published listing count ${lang}`,async({page})=>{
    const scenario:Scenario={active:0};
    await mockApi(page,scenario);
    await page.setViewportSize({width:1280,height:900});
    await page.addInitScript(l=>localStorage.setItem('tsap_lang',l),lang);
    await page.goto(localeHref('/',lang),{waitUntil:'networkidle'});

    // The header renders the same entry for the wide disclosure and the mobile
    // sheet, so presence is asserted as "at least one", absence as exactly none.
    const hubNav=page.locator('header a[href$="/vendors"]');
    const hubFooter=page.locator('footer a[href$="/vendors"]');
    const onboardingNav=page.locator('header a[href$="/vendors/register"]');
    const onboardingFooter=page.locator('footer a[href$="/vendors/register"]');
    const listing=page.getByText('Sri Lakshmi Catering');
    const present=(locator:import('@playwright/test').Locator)=>expect.poll(()=>locator.count()).toBeGreaterThan(0);

    // Empty directory: reachable, but out of navigation, and no empty shelf on the home page.
    await expect(hubNav).toHaveCount(0);
    await expect(hubFooter).toHaveCount(0);
    await present(onboardingNav);
    await present(onboardingFooter);
    await expect(listing).toHaveCount(0);

    // The first published listing brings the hubs back without a reload or a manual toggle.
    scenario.active=1;
    await page.evaluate(()=>window.dispatchEvent(new Event('focus')));
    await present(hubNav);
    await present(hubFooter);
    await present(listing);
    await present(onboardingFooter);

    // Unpublishing the last listing puts them back where they started.
    scenario.active=0;
    await page.evaluate(()=>window.dispatchEvent(new Event('focus')));
    await expect(hubNav).toHaveCount(0);
    await expect(hubFooter).toHaveCount(0);
    await expect(listing).toHaveCount(0);
    await present(onboardingFooter);

    // A hidden hub is still a working page for anyone who follows an old link.
    const response=await page.goto(localeHref('/vendors',lang),{waitUntil:'networkidle'});
    expect(response?.status()).toBe(200);
    await expect(page.locator('h1')).toBeVisible();
    await present(page.locator('header a[href$="/vendors/register"]'));
  });
}
