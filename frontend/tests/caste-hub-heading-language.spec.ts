import{test,expect}from './fixtures/api-stub-guard';
import{localeHref}from'./locale-href';

/* GUARD: every community hub heading on the Telugu /castes page is in Telugu.
 *
 * Four hub headings rendered English-only - "Bestha Gangaputra", "Boya Valmiki",
 * "Gandla Telikula", "Jangam Lingayat" - because a hub name is derived from its
 * CHANNEL title and those four channels serve two names each, so there was no single
 * community to borrow a Telugu name from and the card fell back to the English title.
 * The card carries lang="te-IN" and the telugu class either way, so only the script
 * itself distinguishes a real Telugu heading from an English one. That is what this
 * test reads.
 */

const TELUGU=/[\u0C00-\u0C7F]/;
const PAIRED_HUBS=['బెస్త • గంగపుత్ర','బోయ • వాల్మీకి','గాండ్ల • తెలికుల','జంగం • లింగాయత'];

for(const width of[390,1280])test(`every hub heading is Telugu on the Telugu castes page ${width}`,async({page})=>{
  await page.setViewportSize({width,height:900});
  await page.addInitScript(()=>localStorage.setItem('tsap_lang','te'));
  const all:string[]=[];
  // The directory paginates, so the guard walks every page rather than the first one.
  for(let p=1;p<=8;p++){
    await page.goto(localeHref(p===1?'/castes':`/castes/p/${p}`,'te'));
    await expect(page.locator('html')).toHaveAttribute('lang','te-IN');
    const headings=page.locator('main article h3');
    const count=await headings.count();
    if(!count)break;
    all.push(...(await headings.allInnerTexts()).map((t)=>t.trim()).filter(Boolean));
  }
  expect(all.length).toBeGreaterThan(20);
  const englishOnly=all.filter((t)=>!TELUGU.test(t));
  expect(englishOnly,`hub headings with no Telugu: ${englishOnly.join(' | ')}`).toEqual([]);
  // The four paired hubs specifically: they are the ones that used to fall back.
  for(const name of PAIRED_HUBS)expect(all,`missing hub heading ${name}`).toContain(name);
});
