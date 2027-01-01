import{test,expect}from './fixtures/api-stub-guard';
import{localeHref}from'./locale-href';
import{WORK_TYPES,workTypeLabel}from'../src/lib/telugu-data';

/* GUARD: no Telugu-locale surface may render a raw English occupation value.
 *
 * The occupation filter on /matches was English for every value on the Telugu page,
 * while the community list beside it was Telugu - the community labels sat in a span
 * with a display map behind them and the occupation labels sat in a plain span with
 * none. It was found by eye twice. This file is the check that replaces the eye.
 *
 * The DATA VALUE is what filters and stored profiles are keyed by and never changes;
 * only the label does. A value with no mapping falls through to itself, so a new
 * occupation from the API renders as something a member can read instead of a blank
 * option - and the guard below fails loudly at that point rather than silently.
 */

const TELUGU=/[\u0C00-\u0C7F]/;
const FILTER_VALUES:string[]=["Not Working / Student",...WORK_TYPES];
/* The quick-filter pills above the list are shorter labels for the same two values. */
const RAW_OCCUPATION_LABELS:string[]=[...FILTER_VALUES,"Software / IT","Govt Jobs"];

test('every occupation value the filter offers has a Telugu label',()=>{
  const unmapped=FILTER_VALUES.filter((v)=>!TELUGU.test(workTypeLabel(v,true)));
  expect(unmapped,`occupation values with no Telugu label: ${unmapped.join(' | ')}`).toEqual([]);
  for(const v of FILTER_VALUES)expect(workTypeLabel(v,true),v).not.toBe(v);
});

test('an occupation value with no mapping falls through to itself, not to an empty option',()=>{
  const unknown="Astronaut / Space Systems";
  expect(workTypeLabel(unknown,true)).toBe(unknown);
  expect(workTypeLabel('',true)).toBe('');
});

test('English keeps the raw value and the data key is untouched',()=>{
  for(const v of FILTER_VALUES)expect(workTypeLabel(v,false),v).toBe(v);
  // The filter and the profile store the English value; the label is display only.
  expect(WORK_TYPES).toContain('Software / IT / Tech');
  expect(FILTER_VALUES).toContain('Doctor / Healthcare / Medical');
});

for(const width of[390,1280])test(`the occupation filter reads Telugu on the Telugu page ${width}`,async({page})=>{
  await page.setViewportSize({width,height:900});
  await page.addInitScript(()=>localStorage.setItem('tsap_lang','te'));
  await page.route('**/api/**',r=>r.fulfill({json:{success:true,profiles:[],items:[],total:0}}));
  await page.goto(localeHref('/matches','te'));
  await expect(page.locator('html')).toHaveAttribute('lang','te-IN');
  const anyLabel=page.getByRole('checkbox').first();
  // Narrow viewports open the filter panel behind a button; wide ones render it inline.
  // Clicks that land mid-hydration are swallowed, so the open is retried until the
  // occupation checkboxes are actually on screen.
  await expect(async()=>{
    if(!(await anyLabel.isVisible())){
      const opener=page.getByRole('button',{name:/^ఫిల్టర్లు/});
      if(await opener.count())await opener.first().click({timeout:2000}).catch(()=>{});
      const tab=page.getByRole('button',{name:'ఉద్యోగం',exact:true});
      if(await tab.count())await tab.first().click({timeout:2000}).catch(()=>{});
    }
    await expect(anyLabel).toBeVisible({timeout:3000});
  }).toPass({timeout:30000});
  const labels=(await page.locator('label').allInnerTexts()).map((t)=>t.trim()).filter(Boolean);
  const buttons=(await page.getByRole('button').allInnerTexts()).map((t)=>t.trim()).filter(Boolean);
  const shown=[...labels,...buttons];
  // 1. No raw English occupation value is rendered anywhere on this page, in the
  //    occupation list or in the quick-filter pills above it.
  const rawEnglish=shown.filter((t)=>RAW_OCCUPATION_LABELS.includes(t));
  expect(rawEnglish,`raw English occupation labels rendered: ${rawEnglish.join(' | ')}`).toEqual([]);
  // 2. Every value the filter offers is present, in Telugu.
  for(const v of FILTER_VALUES){
    const te=workTypeLabel(v,true);
    expect(shown,`missing Telugu label for ${v}`).toContain(te);
  }
});
