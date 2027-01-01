import {localeHref} from "./locale-href";
import {BOTTOM_NAV} from "../src/lib/bottom-nav";
import { test, expect, type Locator } from './fixtures/api-stub-guard';

const nativeMenu = (header: Locator) => header.locator('details.header-menu-disclosure');
const menuTrigger = (header: Locator, width: number, lang: string) => width < 1366
  ? nativeMenu(header).locator('summary[aria-controls="mobile-menu"]')
  : header.getByRole('button', { name: lang === 'te' ? 'మరిన్ని' : 'More', exact: true });
const expectMenuOpen = (header: Locator, trigger: Locator, width: number, open: boolean) => width < 1366
  ? expect(nativeMenu(header)).toHaveJSProperty('open', open)
  : expect(trigger).toHaveAttribute('aria-expanded', String(open));
async function openMenu(header: Locator, trigger: Locator, width: number) {
  if (width < 1366) {
    await trigger.click();
    await expectMenuOpen(header, trigger, width, true);
  } else {
    // Keep the existing JS-only desktop diagnostic unchanged.
    await expect(async () => {
      await trigger.click();
      expect(await trigger.getAttribute('aria-expanded')).toBe('true');
    }).toPass({ timeout: 15000 });
  }
}

for(const lang of['en','te'])for(const width of[320,390,1280,1440])for(const route of['/register','/pricing'])test(`core navigation ${lang} ${width} ${route}`,async({page},testInfo)=>{
 await page.setViewportSize({width,height:900});await page.addInitScript(l=>localStorage.setItem('tsap_lang',l),lang);await page.route('**/api/**',r=>r.abort());await page.goto(localeHref(route,lang),{waitUntil:'networkidle'});
 const header=page.locator('header.brand-header'),button=menuTrigger(header,width,lang);await openMenu(header,button,width);const menu=header.locator(width<1366?'#mobile-menu':'#desktop-more-menu');
 if(width<1366)await expect(menu).toHaveCSS('max-height',await page.evaluate(()=>{const cs=getComputedStyle(document.documentElement);const headerH=parseFloat(cs.getPropertyValue('--header-h'))||64;const bar=document.querySelector('nav.mobile-bottom-nav');const barH=bar&&getComputedStyle(bar).display!=='none'?(parseFloat(cs.getPropertyValue('--bottom-nav-h'))||0):0;return `${Math.round(innerHeight-headerH-barH)}px`;}));else await expect(menu).toHaveCSS('opacity','1');
 const L=(en:string,te:string)=>lang==='te'?te:en;for(const[href,enLabel,teLabel]of[['/','Home','హోమ్'],['/matches','Matches','జోడీలు'],['/pricing','Payments','చెల్లింపులు'],['/referral','Referral','రెఫరల్'],['/me','Account','ఖాతా']] as [string,string,string][]){const link=menu.getByRole('link',{name:L(enLabel,teLabel),exact:true});await expect(link).toHaveCount(1);await expect(link).toBeVisible();await expect(link).toHaveAttribute('href',localeHref(href,lang));}
 await page.screenshot({animations:'disabled',path:testInfo.outputPath(`${lang}-${width}-${route.slice(1)}-primary.png`)});
 if(width<1366){await menu.locator('summary').click();await expect(menu.locator(`a[href="${localeHref("/compare",lang)}"]`)).toBeVisible();for(const href of['/second-marriage','/spotlight','/channels','/castes','/safety','/referral/register','/bureau','/vendors/register','/districts','/compare','/pelli-choopulu','/lagna-patrika','/biodata','/muhurtham','/stories','/vendors','/verify'])await expect(menu.locator(`a[href="${localeHref(href,lang)}"]`)).toHaveCount(1);}
 const bottom=page.locator('nav.mobile-bottom-nav');if(route==='/register')await expect(bottom).toHaveCount(0);else{await expect(bottom).toBeVisible({visible:width<1024});if(width<1024)for(const item of BOTTOM_NAV)await expect(bottom.getByRole('link',{name:L(item.en,item.te),exact:true})).toHaveAttribute('href',localeHref(item.href,lang));}
 expect(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1)).toBe(false);await page.screenshot({animations:'disabled',path:testInfo.outputPath(`${lang}-${width}-${route.slice(1)}.png`)});await page.keyboard.press('Escape');await expectMenuOpen(header,button,width,false);await expect(button).toBeFocused();
});

for(const lang of['en','te'])for(const member of[false,true])for(const width of[320,1280,1440])test(`menu session ${lang} ${member?'member':'guest'} ${width}`,async({page})=>{
 await page.setViewportSize({width,height:900});await page.addInitScript(l=>localStorage.setItem('tsap_lang',l),lang);await page.route('**/api/**',r=>r.fulfill({json:new URL(r.request().url()).pathname==='/api/auth/verify'?{valid:member,tsap_id:member?'NAV_MEMBER1234567890123':''}:{success:true,rows:[],profiles:[],total:0}}));await page.goto(localeHref('/register',lang),{waitUntil:'networkidle'});
 const header=page.locator('header.brand-header'),button=menuTrigger(header,width,lang);await openMenu(header,button,width);await expectMenuOpen(header,button,width,true);const menu=header.locator(width<1366?'#mobile-menu':'#desktop-more-menu');await expect(menu.getByRole('link',{name:(lang==='te'?'ఖాతా':'Account'),exact:true})).toHaveAttribute('href',localeHref("/me",lang));
 if(width<1366)await expect(menu.getByRole('link',{name:member?(lang==='te'?'నా ఖాతా':'My account'):(lang==='te'?'లాగిన్':'Login'),exact:true}).first()).toBeVisible();await menu.locator(`a[href="${localeHref("/pricing",lang)}"]`).click();await expect(page).toHaveURL(/\/pricing$/);await expectMenuOpen(header,button,width,false);await button.click();const reopened=header.locator(width<1366?'#mobile-menu':'#desktop-more-menu');await expect(reopened.locator(`a[href="${localeHref("/pricing",lang)}"]`)).toHaveAttribute('aria-current','page');await reopened.locator(`a[href="${localeHref("/",lang)}"]`).click();await expect(page).toHaveURL(new RegExp(lang==='en'?'/en$':'/$'));await expect(page.locator('.wedding-editorial h1')).toBeVisible();await expectMenuOpen(header,button,width,false);
});

for (const javaScriptEnabled of [true, false]) {
  test.describe(`native menu first press JS ${javaScriptEnabled ? 'on' : 'off'}`, () => {
    test.use({ javaScriptEnabled });
    for (const lang of ['en', 'te']) for (const width of [390, 1280]) {
      test(`${lang} ${width} opens once and keeps links`, async ({ page }) => {
        await page.setViewportSize({ width, height: 900 });
        let releaseScripts = () => {};
        let heldScripts = 0;
        if (javaScriptEnabled) {
          const gate = new Promise<void>(resolve => { releaseScripts = resolve; });
          await page.route('**/_next/static/**/*.js', async route => {
            heldScripts++;
            await gate;
            await route.continue();
          });
        }
        try {
          await page.goto(localeHref('/', lang), { waitUntil: 'commit' });
          const header = page.locator('header.brand-header');
          const details = nativeMenu(header);
          const summary = menuTrigger(header, width, lang);
          await expect(summary).toBeVisible();
          const target = await summary.boundingBox();
          expect(target?.width).toBeGreaterThanOrEqual(44);
          expect(target?.height).toBeGreaterThanOrEqual(44);
          await expect(details).toHaveJSProperty('open', false);
          await expect(summary).not.toHaveAttribute('aria-expanded', /./);
          await summary.click();
          await expect(details).toHaveJSProperty('open', true);
          if (javaScriptEnabled) {
            expect(heldScripts).toBeGreaterThan(0);
            releaseScripts();
            await page.waitForLoadState('networkidle');
            // A press before hydration is not useful if hydration closes the drawer.
            await expect(details).toHaveJSProperty('open', true);
          }
          const drawer = header.locator('#mobile-menu');
          await expect(drawer).toBeVisible();
          const login = drawer.locator(`a[href="${localeHref('/login', lang)}"]`).first();
          await expect(login).toBeVisible();
          await expect(drawer.locator(`a[href="${localeHref('/register', lang)}"]`)).toHaveCount(0);
          const rowBox = await login.locator('..').boundingBox();
          const loginBox = await login.boundingBox();
          expect(loginBox?.width).toBe(rowBox?.width);
          await summary.press('Space');
          await expect(details).toHaveJSProperty('open', false);
          await expect(drawer).toBeHidden();
          await summary.press('Enter');
          await expect(details).toHaveJSProperty('open', true);
          const pricing = localeHref('/pricing', lang);
          await drawer.locator(`a[href="${pricing}"]`).first().click();
          await expect(page).toHaveURL(url => url.pathname === pricing);
        } finally {
          releaseScripts();
        }
      });
    }
  });
}
