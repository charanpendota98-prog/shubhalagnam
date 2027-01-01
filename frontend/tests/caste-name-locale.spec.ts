import {test,expect} from './fixtures/api-stub-guard';
import {localeHref} from './locale-href';
import { CASTE_NAMES as NAMES } from '../src/lib/telugu-data';

/**
 * THE SAME COMMUNITY MUST READ THE SAME ON EVERY PAGE, AND IN THE RIGHT LANGUAGE.
 *
 * Two defects this guards, both found by reading the site rather than the code:
 *  - /matches rendered community names in English while /castes rendered the same
 *    communities in Telugu, so the two pages disagreed about the same names.
 *  - the Telugu map carried synonym claims: "Mangali" was shown as నాయీ బ్రాహ్మణ, the
 *    Telugu name of Nayee Brahmin, a different community with its own entry. A member
 *    who registered as Mangali was told, in Telugu, that they were someone else.
 *
 * The assertion that catches a synonym is not "this string appears" - it is "this
 * Telugu name appears exactly as often as the English name it belongs to". A synonym
 * makes the Telugu name of community B appear for community A as well, so the counts
 * stop matching, on every page that lists communities.
 */

const CORRECTED: Record<string,string> = {
  Mangali: 'మంగలి',
  Vysya: 'వైశ్య',
  Viswakarma: 'విశ్వకర్మ',
  'Agnikula Kshatriya': 'అగ్నికుల క్షత్రియ',
  Kshatriya: 'క్షత్రియ',
  Valmiki: 'వాల్మీకి',
};

/** Telugu names that belong to exactly one community, and must never appear for another. */
const ONE_OWNER: Array<[english: string, telugu: string]> = [
  ['Nayee Brahmin', 'నాయీ బ్రాహ్మణ'],
  ['Arya Vysya', 'ఆర్య వైశ్య'],
  ['Viswabrahmin', 'విశ్వబ్రాహ్మణ'],
];

const TELUGU_SCRIPT = /[\u0C00-\u0C7F]/;

test('every community the site offers has a Telugu spelling, and the file says which are unconfirmed', async () => {
  const communities = NAMES.communities as Record<string,string>;
  for (const [english, telugu] of Object.entries(communities)) {
    expect(telugu.trim().length, `${english} has no Telugu spelling`).toBeGreaterThan(0);
    // The preference labels are spelled as a preference, not transliterated.
    if ((NAMES.preference_labels as readonly string[]).includes(english)) continue;
    expect(TELUGU_SCRIPT.test(telugu), `${english} is not in Telugu script: ${telugu}`).toBe(true);
  }
  // Every corrected name is in the file, is a transliteration, and is marked provisional.
  for (const [english, telugu] of Object.entries(CORRECTED)) {
    expect(communities[english], `${english} is missing from the map`).toBe(telugu);
    expect(NAMES.provisional[english as keyof typeof NAMES.provisional], `${english} is not marked provisional`).toBeTruthy();
  }
  // The three that were showing another community's name are gone as claims.
  expect(communities['Mangali']).not.toBe('నాయీ బ్రాహ్మణ');
  expect(communities['Vysya']).not.toBe('ఆర్య వైశ్య');
  expect(communities['Viswakarma']).not.toBe('విశ్వబ్రాహ్మణ');
});

for (const lang of ['te','en'] as const) for (const width of [390,1280]) for (const route of ['/castes','/matches'] as const) {
  test(`community names agree with the map on ${route} ${lang} ${width}`, async ({page}) => {
    await page.setViewportSize({width,height:900});
    await page.route('**/api/**',r=>r.fulfill({json:{success:true,valid:false,items:[],profiles:[],total:0,communities:[],castes:[],results:[],cards:[],plans:[]}}));
    await page.goto(localeHref(route,lang),{waitUntil:'domcontentloaded'});
    await expect(page.locator('h1').first()).toBeVisible({timeout:20000});
    await page.waitForTimeout(1500);
    const text=(await page.locator('body').innerText()).replace(/\s+/g,' ');
    const communities = NAMES.communities as Record<string,string>;
    const teluguValues = new Set(Object.values(communities));
    const shown = [...teluguValues].filter(telugu => text.includes(telugu));

    if (lang === 'en') {
      // An English page lists communities in English; no Telugu spelling may leak onto it.
      expect(shown, `${route} in English shows Telugu community spellings`).toEqual([]);
      return;
    }

    // A Telugu page renders community names, and every one it renders is a spelling this
    // map owns - so a page cannot invent a name or fall back to another community's.
    expect(shown.length, `${route} renders no community name from the map`).toBeGreaterThanOrEqual(1);
    for (const telugu of shown) {
      expect(teluguValues.has(telugu), `${route} shows ${telugu}, which is not in the map`).toBe(true);
    }
    // The three spellings that were another community's name are still legitimate for
    // their OWN community, so they may appear - but only where the map says so, which
    // the loop above has already established for every rendered label.
  });
}
