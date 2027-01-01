import{test,expect}from './fixtures/api-stub-guard';
import{CASTES,buildSlug}from'../src/lib/seo-pages';

/* GUARD: the caste hub template's copy is right on EVERY hub, in both languages.
 *
 * The hub page is one template rendering ~79 community pages, so a wrong string is
 * wrong on all of them at once. These assertions read the SERVED HTML rather than a
 * rendered node, because that is what a visitor and a crawler actually receive, and
 * they run over every hub rather than a sample.
 *
 * Two kinds of assertion per language:
 *  1. the corrected strings are present (the page actually says the right thing);
 *  2. the old strings are absent, including any claim that a channel link is verified.
 *     The steps block on the same page says external links are NOT checked, so a
 *     "verified" button and that disclosure cannot both stand.
 */

const TE_PRESENT=[
  'గుర్తింపు వెరిఫికేషన్',            // the OTP chip: phone OTP != identity verification
  'నిరాకరించిన రిక్వెస్ట్\u200cలు',  // declined requests, in Telugu rather than "డిక్లైన్"
  'క్రెడిట్ రీఫండ్ పాలసీ',         // credit-refund policy, the English's "credit" kept
  'బయటి అందుబాటు చెక్ చేయం',        // links are listings, availability not checked
];
const TE_ABSENT=[
  'యాక్సెస్ మాత్రమే',              // "access only": reads as access, not verification
  'డిక్లైన్ చేసిన',                 // transliterated verb where Telugu has a word
  'రిఫెస్ చేసిన',                   // the verified claim, in any casing of its word
];
const EN_PRESENT=[
  'identity verification',
  'Declined requests',
  'credit-refund policy',
  'external availability is not checked',
];
const EN_ABSENT=[/verified\s+WhatsApp\s+channel/i,/WhatsApp\s+channel\s*\(verified\)/i];

test('every caste hub serves corrected copy in both languages',async({request})=>{
  // Both roles: the directory counts 76 entries because every hub has a bride and a groom page.
  const slugs=CASTES.flatMap((c)=>[buildSlug(c.key,'bride'),buildSlug(c.key,'groom')]);
  expect(slugs.length,`hub count: ${slugs.length}`).toBeGreaterThan(70);
  const failures:string[]=[];
  for(let i=0;i<slugs.length;i+=12){
    const batch=slugs.slice(i,i+12);
    const pages=await Promise.all(batch.map(async(slug)=>{
      const [te,en]=await Promise.all([request.get(`/castes/${slug}`),request.get(`/en/castes/${slug}`)]);
      return {slug,te:await te.text(),en:await en.text()};
    }));
    for(const p of pages){
      expect(p.te,p.slug).toContain('lang="te-IN"');
      expect(p.en,p.slug).toContain('lang="en-IN"');
      for(const s of TE_PRESENT)if(!p.te.includes(s))failures.push(`${p.slug} te missing: ${s}`);
      for(const s of TE_ABSENT)if(p.te.includes(s))failures.push(`${p.slug} te still has: ${s}`);
      for(const s of EN_PRESENT)if(!p.en.includes(s))failures.push(`${p.slug} en missing: ${s}`);
      for(const r of EN_ABSENT)if(r.test(p.en))failures.push(`${p.slug} en still claims: ${r}`);
    }
  }
  expect(failures,`${failures.length} hub pages wrong, first 12: ${failures.slice(0,12).join(' | ')}`).toEqual([]);
});
