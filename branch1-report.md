# Branch 1: Telugu localisation, chrome and page-copy jargon

Base `3e73c95a` (main). Branch `localisation/te-chrome-and-jargon`, head `5cc0c91`. Not pushed.
58 files: 54 frontend source files, `backend/vendors.py`, and three audit scripts (`frontend/audit/render.mjs`, `scan.mjs`, `stub-backend.mjs`) that make the proof repeatable.

## How it was proved

`audit/render.mjs` builds nothing itself; it drives the already-built app in Chromium at 1366x900, opens the header disclosures, and dumps per route: header text, header item labels, `<main>` text, every visible leaf text node, the HTML, and a screenshot. 43 public Telugu routes.

`audit/scan.mjs` tokenises every Latin-script word in those dumps and reports each one that is not on the allow-list below.

| pass | routes | Latin hits | distinct | header hits | header distinct |
|---|---|---|---|---|---|
| before (`3e73c95a`) | 43 | 8309 | 1048 | 594 | 23 |
| after (`5cc0c91`) | 43 | 7385 | 1029 | 102 | 16 |

The 102 remaining header hits are 86 x "English" in the language toggle (2 per route, stays by ruling) plus 16 page-level words on `/vendors`, `/referral`, `/safety` that are either in the vendors branch or still on the list below.

## Allow-list, with why each class stays Latin

1. **Brand and legal names**: Mana Vivaha, Manavivaha, manavivaha.in, TSAP. A product name is not translated.
2. **Payment and platform names**: UPI, Razorpay, Cashfree, PhonePe, Paytm, BHIM, Visa, Mastercard, RuPay, WhatsApp, Telegram, Instagram, YouTube, Facebook, Gmail, Google, Play Store, Android, iOS, PWA. Payment gateways and app stores require these verbatim; the rest are proper nouns.
3. **Units, formats, identifiers**: HD, JPG, PNG, PDF, MB, KB, GB, km, cm, ft, in, AM/PM, OTP, QR, ID, DOB, NRI, B2B, GST, UTR, KYC, SMS, URL, WiFi, No., OC/BC/SC/ST. Unit symbols and statutory category abbreviations are read as symbols, not words.
4. **"English" in the language toggle**: a language named in its own script. Ruled by main.
5. **Everyday English Cherry has said to keep** (memory `manavivaha-ui-design`, and the existing `scripts/i18n-audit.mjs` allow-list): login, account, profile, photo, plan, payment, credit, match, search, filter, save, shortlist, call, message, email, phone, app, badge, free, premium, admin, settings, report, block, share, download, upload, edit, delete, cancel, submit, next, back, home, menu, page, tab, list, view, click, tap, button, form, data, internet, Age, Height, Place, Min, Max, Star, Rasi, Gothram, status, time, date, day, month, year, video, name, address, city, state.

Everything else is a hit. Jargon that looks like English but is our coinage (listing, placement, rotation, impressions, enquiries, reach, delivery, distribution, promo, kit, eligibility, configured, dashboard, package) is deliberately **not** on the list.

## Per-hit decisions: term families changed

Example sentence shown for each family, taken from the rendered page.

| Old (in Telugu copy) | New | Why | Example |
|---|---|---|---|
| Studios (nav) | సేవలు | Not a brand; it labels six wedding tools. Everyday word beats a transliteration. | సేవలు ▾ |
| More (nav) | మరిన్ని | Same. | మరిన్ని ▾ |
| Menu / Explore / Partners (mobile menu groups) | మెనూ / అన్వేషించండి / భాగస్వాములు | Section headings in the reader's language. | అన్వేషించండి |
| Compare Profiles, TS & AP Districts (hardcoded, rendered in Telugu mode too) | ప్రొఫైల్స్ పోల్చండి, తెలంగాణ & ఆంధ్ర జిల్లాలు | These two were the only dropdown items with no Telugu branch at all. | ప్రొఫైల్స్ పోల్చండి |
| "పునర్వివాహం (Second Marriage)" | పునర్వివాహం | The gloss duplicated the label; English already shows "Second Marriage". | పునర్వివాహం |
| "Profile verify" | ప్రొఫైల్ వెరిఫై | వెరిఫై is the loanword in use, per ruling. | ప్రొఫైల్ వెరిఫై |
| "మీ business చేర్చండి" | మీ వ్యాపారం చేర్చండి | వ్యాపారం is the everyday word a vendor uses. | మీ వ్యాపారం చేర్చండి |
| accepted-request account views లో | అంగీకరించిన రిక్వెస్ట్‌ల పేజీలో | "account views" was our coinage; it means the page where accepted requests sit. | సంప్రదింపు వివరాలు అంగీకరించిన రిక్వెస్ట్‌ల పేజీలో కనిపిస్తాయి. |
| contact access / contact details | సంప్రదింపు వివరాలు | Same meaning, no jargon. | ప్రొఫైల్ యజమాని అంగీకరించాక సంప్రదింపు వివరాలు కనిపిస్తాయి. |
| Owner accept చేసిన తర్వాత | ప్రొఫైల్ యజమాని అంగీకరించాక | "Owner accept" mixed two languages mid-sentence. | ప్రొఫైల్ యజమాని అంగీకరించాక |
| notification delivery హామీ లేదు / delivery/read నిర్ధారణ కాదు | సందేశం చేరుతుందని హామీ లేదు / చేరిందా, చదివారా అనేది నిర్ధారణ కాదు | Says the same legal thing in words a reader parses. | సందేశం చేరుతుందని హామీ లేదు. |
| Interest (verb and noun) | ఆసక్తి రిక్వెస్ట్ | Ruled term. | ఆసక్తి రిక్వెస్ట్ పంపండి. |
| Other / self-described | ఇతర / మీరే రాసుకున్నది | Registration fallback label; "self-described" is jargon. | జాబితాలో సరైన పేరు లేకపోతే ఇతర / మీరే రాసుకున్నది ఎంచుకోండి. |
| listing / listings / Directory | జాబితా / జాబితాలు | జాబితా is what a shopkeeper calls a list. | వెబ్‌సైట్ జాబితాలో 180 రోజులు |
| package | ప్యాకేజీ | Everyday loanword, already in use. | ప్యాకేజీ ధరలు |
| dashboard | పేజీ | "Dashboard" means nothing to a 60-year-old vendor. | మీకు వచ్చిన విచారణలు మీ పేజీలో నమోదు అవుతాయి. |
| enquiries | విచారణలు | Plain word. | విచారణలు |
| configured | సెట్ చేసిన | | సెట్ చేసిన ఆలస్యం |
| eligibility / eligible | అర్హత / అర్హత ఉన్న | | అర్హత ఉన్న రివార్డులు |
| impressions / reach | ఎంతమంది చూస్తారు / ఎంతమంది చేరుతారు | Nobody reads "impressions" outside advertising. | ఎంతమంది చూస్తారు లేదా ఎప్పుడూ ముందు కనిపిస్తారనే హామీ కాదు. |
| placement / rotation | ప్రకటన చోటు | | వెబ్‌సైట్‌లో ప్రకటన చోటు పొందే అవకాశం |
| గ్యారంటీ | హామీ | One word for one idea; the file mixed both. | హామీ లేదు |
| identity verification / identity | గుర్తింపు వెరిఫై / గుర్తింపు | | గుర్తింపు వెరిఫై |
| zone chips: Studio / Community / Plans / Offline (English in the Telugu slot) | సాధనాలు / సమాజం / ప్లాన్లు / ఆఫ్‌లైన్ | Page-frame chips that had no Telugu at all on 18 routes. | సమాజం |
| labelTe: Advanced match search, Saved searches, Safety centre, Privacy controls, Terms & boundaries, Refund policy, Plans & credits, Referral studio | మెరుగైన సంబంధాల వెతుకుడు, సేవ్ చేసిన వెతుకుడులు, భద్రతా కేంద్రం, గోప్యత ఎంపికలు, నిబంధనలు & హద్దులు, రిఫండ్ విధానం, ప్లాన్లు & క్రెడిట్లు, రెఫరల్ సాధనాలు | Same class: English sitting in a `Te` slot. | భద్రతా కేంద్రం |
| destinations | లింకులు / చోటు | | మేము ఇచ్చిన లింకులు మాత్రమే |
| "ఫ్రీగా ... మొదటి 3 interest requests ఫ్రీ" | "ఉచితంగా ... మొదటి 3 ఆసక్తి రిక్వెస్ట్లు ఉచితం" | Term only; the number 3 is untouched. | మొదటి 3 ఆసక్తి రిక్వెస్ట్లు ఉచితం |

## Flagged, not changed (per your rule on numbers and commitments)

- `HomeVendorsShowcase`: "₹149 ప్యాకేజ్ ... ₹499" line still carries promo/kit/listing jargon. The meaning is tied to two prices.
- `QuickUnlockModal`: "30 రోజుల validity" line. Validity period.
- `spotlight` consent paragraph (consent to publish profile and media after payment). Consent wording.
- `/privacy`, `/refund` refund and credit wording. Legal page work item.
- `/terms` and `/privacy` body beyond the two lines I changed. Legal work item.

## Method note for the register table (branch 2)

Per word, count the competing forms across `frontend/src` at `3e73c95a` with a plain substring count over the tree, split by Telugu string literals versus code, and report file counts next to occurrence counts so a single file with 40 hits does not look like 40 files of drift.
