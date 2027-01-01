import {localeHref} from "./locale-href";
import {test,expect} from './fixtures/api-stub-guard';
import fs from 'node:fs';

/**
 * Real-build screenshots of the caste page's two channel states, at the two widths the
 * house rule names - 1280 and 390 - in both locales.
 *
 * The page resolves its channel links from /api/channels/join, so the state is chosen by
 * the stub, not by markup injected after the fact: an empty map renders the absence line,
 * and a map carrying an entry for the community's own key renders the populated branch.
 * Both are the built component doing its own work, which is the point - the populated
 * state is the one that must not break, and until this spec nothing photographed it.
 *
 * The map is keyed by the channel key the page looks up (c_reddy_bride), not by the URL slug.
 */
const out='artifacts/caste-channel-states';fs.mkdirSync(out,{recursive:true});
const TG='https://t.me/reddybridecommunity';
const WA='https://chat.whatsapp.com/AbCdEfGhIjKlMnOpQrSt';
const EMPTY={success:true,items:[],links:{}};
const POPULATED={success:true,items:[],links:{c_reddy_bride:{telegram:TG,whatsapp:WA}}};
const absence=(lang:string)=>lang==='te'?'ఈ సమాజానికి ఛానల్ లింక్ ఇంకా నమోదు కాలేదు.':"This community's channel link is not recorded yet.";
const recorded=(lang:string)=>lang==='te'?'లింక్ నమోదైంది':'LINK RECORDED';

for(const lang of ['en','te'])for(const width of [1280,390]){
  test(`caste channel state, nothing listed, ${lang} ${width}`,async({page})=>{
    await page.setViewportSize({width,height:900});
    await page.addInitScript(l=>localStorage.setItem('tsap_lang',l),lang);
    await page.route('**/api/**',r=>r.fulfill({json:EMPTY}));
    await page.route('**/api/channels/join',r=>r.fulfill({json:EMPTY}));
    const errors:string[]=[];page.on('pageerror',e=>errors.push(e.message));
    await page.goto(localeHref('/castes/adi_andhra-bride',lang));
    // The absence is stated once, quietly. Neither the badge nor the old hero button is here,
    // and there is no channel destination anywhere on the page to click.
    await expect(page.getByText(absence(lang),{exact:true})).toBeVisible();
    await expect(page.getByText(recorded(lang),{exact:true})).toHaveCount(0);
    // The old badge and the old hero sentence no longer exist in the component, so there is no
    // stable copy to assert against: the number of links inside the card is the structural fact.
    // Empty state keeps exactly one, the "All N channels" directory link.
    expect(await page.locator('aside > div').first().locator('a').count()).toBe(1);
    expect(await page.locator('a[href^="https://t.me/"]').count()).toBe(0);
    expect(await page.locator('a[href^="https://chat.whatsapp.com/"]').count()).toBe(0);
    expect(errors).toEqual([]);
    await page.screenshot({path:`${out}/${lang}-${width}-empty.png`,fullPage:true});
    await page.locator('aside > div').first().screenshot({path:`${out}/${lang}-${width}-empty-card.png`});
  });

  test(`caste channel state, link listed, ${lang} ${width}`,async({page})=>{
    await page.setViewportSize({width,height:900});
    await page.addInitScript(l=>localStorage.setItem('tsap_lang',l),lang);
    await page.route('**/api/**',r=>r.fulfill({json:EMPTY}));
    await page.route('**/api/channels/join',r=>r.fulfill({json:POPULATED}));
    const errors:string[]=[];page.on('pageerror',e=>errors.push(e.message));
    await page.goto(localeHref('/castes/reddy-bride',lang));
    // The destinations come FIRST, because they are what proves the directory response was
    // applied: until /api/channels/join resolves the component falls back to the registry's own
    // links, and both the badge and the anchors exist in that fallback too. A web-first matcher
    // retries until the state settles; a one-shot count would read whatever happened to be on
    // screen at that instant, which is how this spec failed twice for two different reasons.
    const card = page.locator('aside > div').first();
    await expect(card.locator(`a[href="${TG}"]`)).toHaveCount(1);
    await expect(card.locator(`a[href="${WA}"]`)).toHaveCount(1);
    // Only now does the badge mean what it looks like it means: the directory answered, and the
    // card states the resolved link once. On its own this assertion proves only that some badge
    // rendered - it passes in the registry fallback as well.
    await expect(page.getByText(recorded(lang),{exact:true})).toBeVisible();
    await expect(page.getByText(absence(lang),{exact:true})).toHaveCount(0);
    const tg=page.getByRole('link',{name:lang==='te'?'నమోదైన Telegram లింక్ తెరవండి':'Open the recorded Telegram link',exact:true});
    await expect(tg.first()).toHaveAttribute('href',TG);
    const wa=page.getByRole('link',{name:lang==='te'?'లిస్టు చేసిన WhatsApp ఛానల్ తెరవండి':'Open listed WhatsApp channel',exact:true});
    await expect(wa.first()).toHaveAttribute('href',WA);
    expect(errors).toEqual([]);
    await page.screenshot({path:`${out}/${lang}-${width}-listed.png`,fullPage:true});
    await page.locator('aside > div').first().screenshot({path:`${out}/${lang}-${width}-listed-card.png`});
  });
}
