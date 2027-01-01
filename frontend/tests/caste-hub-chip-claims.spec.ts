import{test,expect}from './fixtures/api-stub-guard';
import{localeHref}from'./locale-href';

/* GUARD: a chip and its translation must make the SAME CLAIM, not just be present.
 *
 * The OTP chip read "Phone OTP (if completed) ≠ identity verification" in English and
 * "OTP = phone number access only" in Telugu. Both strings existed, both rendered, and
 * every test passed - because a test that reads one language cannot see that the other
 * one says something different. An English reader was told what OTP does not prove; a
 * Telugu reader was told something about their number being accessed.
 *
 * So these assertions compare the two languages against each other, chip by chip:
 * the same number of chips, the same numerals, and the same negation. A chip that
 * carries a claim-bearing English word must carry its Telugu counterpart.
 */

const TELUGU=/[\u0C00-\u0C7F]/;
const EN_NEG=/\b(not|no|never|without|cannot|none)\b|≠|n't/i;
const TE_NEG=/కాదు|లేదు|లేక|లేరు|లేవు|లేని|కావద్దు|వద్దు|ఉండదు|రాదు|≠/;
/** English claim word -> the Telugu the same chip must carry when it makes that claim. */
const CLAIM_PAIRS:[RegExp,RegExp,string][]=[
  [/\bidentity verification\b/i,/గుర్తింపు|వెరిఫికేషన్/,'identity verification'],
  [/\bcredit-refund\b/i,/క్రెడిట్/,'credit'],
  [/\boptional\b/i,/ఐచ్ఛిక|ఇష్టం/,'optional'],
];
const CHIP='span[class*="rounded-full"][class*="bg-white/10"]';

test('every hero chip makes the same claim in both languages',async({page})=>{
  const read=async(lang:'te'|'en')=>{
    await page.goto(localeHref('/castes/reddy-bride',lang));
    await expect(page.locator('html')).toHaveAttribute('lang',`${lang}-IN`);
    // The same class is used by the channel buttons beside the chips ("Telegram", "WhatsApp"),
    // which carry no claim; a chip is a phrase or carries a number.
    return (await page.locator(CHIP).allInnerTexts()).map((t)=>t.trim()).filter((t)=>t&&(/\s/.test(t)||/\d/.test(t)||TELUGU.test(t)));
  };
  const te=await read('te');
  const en=await read('en');
  expect(te.length,`te chips: ${te.join(' | ')}`).toBeGreaterThan(3);
  expect(en.length,`en chips: ${en.join(' | ')}`).toBe(te.length);
  for(let i=0;i<Math.min(te.length,en.length);i++){
    const [t,e]=[te[i],en[i]];
    expect(TELUGU.test(t),`chip ${i} is not Telugu: ${t}`).toBeTruthy();
    expect(TELUGU.test(e),`chip ${i} is not English: ${e}`).toBeFalsy();
    expect((t.match(/\d+/g)||[]).join(','),`chip ${i}: ${t} | ${e}`).toBe((e.match(/\d+/g)||[]).join(','));
    expect(TE_NEG.test(t),`chip ${i} negation differs between languages: ${t} | ${e}`).toBe(EN_NEG.test(e));
    for(const [enRe,teRe,label] of CLAIM_PAIRS)
      if(enRe.test(e))expect(teRe.test(t),`chip ${i} drops "${label}" in Telugu: ${t} | ${e}`).toBeTruthy();
  }
});
