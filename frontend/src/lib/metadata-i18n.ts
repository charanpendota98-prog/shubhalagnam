import { articleBySlug } from "@/lib/blog";
import type { Lang } from "@/lib/lang";

type Copy = { title: string; description: string };
type LocalizedCopy = Record<Lang, Copy>;

const ROUTE_COPY: Record<string, LocalizedCopy> = {
  "/about": {
    te: { title: "మా గురించి", description: "మన వివాహ ఏమిటి, ఎవరి కోసం, వెరిఫికేషన్ నిజంగా ఎలా జరుగుతుంది, మరియు ఇప్పుడు చెల్లింపులు ఎందుకు తెరవలేదు." },
    en: { title: "About", description: "What Mana Vivaha is, who it serves, how verification actually works through manual review and badges, and why paid checkout is not open yet." },
  },
  "/": {
    te: { title: "తెలుగు మ్యాట్రిమోనీ", description: "తెలంగాణ, ఆంధ్రప్రదేశ్ కుటుంబాల కోసం Mana Vivaha మ్యాట్రిమోనీ సేవలు, ప్రొఫైల్ నియంత్రణలు, సమాజం డైరెక్టరీ." },
    en: { title: "Telugu Matrimony & Matchmaking", description: "Explore member-submitted profiles, selected community directories, and privacy controls across Telangana and Andhra Pradesh. Verification status is shown individually; matches and delivery are not guaranteed." },
  },
  "/biodata": {
    te: { title: "వివాహ బయోడేటా", description: "మీరు ఇచ్చిన వివరాలతో సంప్రదాయ తెలుగు వివాహ బయోడేటా రూపొందించి, HD JPGగా డౌన్‌లోడ్ చేసి WhatsAppలో పంచుకోండి." },
    en: { title: "Marriage Biodata Maker", description: "Create a traditional Telugu marriage biodata from the details you enter, then download it as an HD JPG and share it on WhatsApp." },
  },
  "/blog": {
    te: { title: "వివాహ సూచనలు మరియు గైడ్స్", description: "ప్రొఫైల్ తయారీ, ఆన్‌లైన్ భద్రత, వివాహ పరిచయాల కోసం ఆచరణాత్మక మార్గదర్శకాలు." },
    en: { title: "Matrimony Advice & Guides", description: "Practical guides to profile writing, online safety, and thoughtful marriage introductions." },
  },
  "/bureau": {
    te: { title: "మ్యారేజ్ బ్యూరో సేవలు", description: "మ్యారేజ్ బ్యూరోలు మరియు ఏజెంట్ల కోసం B2B రిక్వెస్ట్-క్రెడిట్ ప్లాన్లు; బల్క్ నమోదు, నెలవారీ రిపోర్ట్ లేదా ఛానల్ పోస్టింగ్ ఇవి ఇవ్వవు." },
    en: { title: "Marriage Bureau Services", description: "B2B request-credit plans for marriage bureaus and agents. The package does not include bulk registration, monthly reports or channel posting." },
  },
  "/castes": {
    te: { title: "సమాజం మ్యాట్రిమోనీ డైరెక్టరీ", description: "ఎంపిక చేసిన తెలుగు సమాజం డైరెక్టరీలు, అందుబాటులో ఉన్న ప్రొఫైళ్లు మరియు లిస్టెడ్ ఛానళ్లు చూడండి." },
    en: { title: "Community Matrimony Directory", description: "Browse selected Telugu community directories, available profiles, and listed channels. Community names are not exhaustive and may be self-described." },
  },
  "/channels": {
    te: { title: "ఛానల్ డైరెక్టరీ", description: "ప్రాంతీయ, మత, సమాజం విభాగాల వారీగా లిస్టెడ్ Telegram మరియు WhatsApp ఛానళ్లను చూడండి." },
    en: { title: "Channel Directory", description: "Browse listed Telegram and configured WhatsApp channels by region and community. External link availability and post delivery are not guaranteed." },
  },
  "/compare": {
    te: { title: "సంబంధాల పోలిక", description: "రెండు లేదా మూడు సభ్యుల ప్రొఫైళ్లను పక్కపక్కన పోల్చండి — నిజమైన సభ్యత్వ సంఖ్యలతో; కల్పిత సభ్యులు లేదా ఊహించిన స్కోర్లు లేవు." },
    en: { title: "Profile Comparison", description: "Compare two or three member profiles side by side using real membership numbers. No invented members or guessed compatibility scores." },
  },
  "/control": {
    te: { title: "కంట్రోల్ ప్యానెల్", description: "అధికారిక నిర్వహణ సాధనాలు." },
    en: { title: "Control Panel", description: "Restricted operational tools for authorized staff." },
  },
  "/control/login": {
    te: { title: "కంట్రోల్ లాగిన్", description: "అధికారిక సిబ్బంది కోసం సురక్షిత లాగిన్." },
    en: { title: "Staff Sign In", description: "Secure sign-in for authorized Mana Vivaha staff." },
  },
  "/contact": {
    te: { title: "సంప్రదింపు", description: "సహాయం, ఫిర్యాదులు మరియు రీఫండ్ కోసం ఎలా సంప్రదించాలి." },
    en: { title: "Contact", description: "How to reach support for help, complaints and refunds." },
  },
  "/contact/resolve": {
    te: { title: "సంప్రదింపు లింక్", description: "సభ్యుడు పంచుకున్న సంప్రదింపు QR లింక్. ఫోన్ నంబర్ ఇక్కడ చూపబడదు." },
    en: { title: "Contact Link", description: "A contact QR link shared by a member. The phone number is never shown on this page." },
  },
  "/data-deletion": {
    te: { title: "ఖాతా తొలగింపు", description: "తొలగింపు ఏమి చేస్తుంది, ఏమి చేయదు, పూర్తి erasure ఎలా అడగాలి." },
    en: { title: "Account deletion", description: "What deleting an account does and does not do, and how to ask for full erasure." },
  },
  "/data-rights": {
    te: { title: "మీ డేటా హక్కులు", description: "మీ డేటా మీద ఉన్న హక్కులు, ఏ అభ్యర్థన ఎక్కడ అడగాలి." },
    en: { title: "Your data rights", description: "The rights you have over your data and where to send each request." },
  },
  "/districts": {
    te: { title: "జిల్లాల వారీగా మ్యాట్రిమోనీ", description: "తెలంగాణ మరియు ఆంధ్రప్రదేశ్ జిల్లాల వారీగా సభ్యులు సమర్పించిన ప్రొఫైళ్లను చూడండి." },
    en: { title: "District Matrimony Directory", description: "Browse member-submitted matrimony profiles by district across Telangana and Andhra Pradesh." },
  },
  "/help": {
    te: { title: "సహాయం", description: "ప్రొఫైల్, భద్రత, రీఫండ్ మరియు నిబంధనల గురించి సాధారణ ప్రశ్నల లింకులు." },
    en: { title: "Help", description: "Links to common questions about profiles, safety, refunds and terms." },
  },
  "/lagna-patrika": {
    te: { title: "లగ్న పత్రిక స్టూడియో", description: "మీరు అందించిన వివాహ వివరాలతో తెలుగు లగ్న పత్రిక రూపొందించండి." },
    en: { title: "Lagna Patrika Studio", description: "Create a traditional Telugu wedding invitation using the details you provide." },
  },
  "/login": {
    te: { title: "సభ్యుల లాగిన్", description: "మీ ఇన్‌బాక్స్, రిక్వెస్ట్‌లు, సేవ్ చేసిన సంబంధాలను చూడటానికి ఫోన్ నంబర్ మరియు పాస్‌వర్డ్‌తో లాగిన్ అవ్వండి." },
    en: { title: "Member Sign In", description: "Sign in with your phone number and password to see your inbox, interest requests and saved matches." },
  },
  "/matches": {
    te: { title: "వివాహ సంబంధాలు", description: "మీ ఎంపికల ప్రకారం అందుబాటులో ఉన్న సభ్యుల ప్రొఫైళ్లను వెతకండి." },
    en: { title: "Matrimony Matches", description: "Find available member-submitted profiles using your search preferences." },
  },
  "/me": {
    te: { title: "నా ఖాతా", description: "మీ ప్రొఫైల్, ప్రాధాన్యతలు మరియు ఖాతా రిక్వెస్ట్లను నిర్వహించండి." },
    en: { title: "My Account", description: "Manage your profile, preferences, and account requests." },
  },
  // The title is the page's OWN heading, not a fresh translation: the same string the
  // /me/privacy page renders as its h1 (frontend/src/app/(telugu)/me/privacy/page-client.tsx,
  // COPY.te.title and COPY.en.title). A metadata title that differs from the page heading
  // reads as two different pages to a member and to a search engine, and the Telugu here is
  // settled copy a member has already met on the screen itself. The descriptions are the
  // page's own intro line in each language, from the same COPY block.
  "/me/privacy": {
    te: { title: "మీ జనన వివరాలు, ఫోటో ఎవరు చూడగలరు", description: "ఒక్కొక్కరికి మీరే నిర్ణయిస్తారు. మీరు సేవ్ చేసే వరకు ఇక్కడ ఏదీ మారదు." },
    en: { title: "Who can see your birth details and your photo", description: "You decide this one person at a time. Nothing here changes what other members already see until you save it." },
  },
  "/muhurtham": {
    te: { title: "వివాహ ముహూర్తాల సూచిక", description: "ముహూర్తాల తేదీలు మరియు సమయాల సూచిక. కార్యక్రమాన్ని ఖరారు చేసే ముందు స్థానిక నిపుణుడితో వెరిఫై చేయండి." },
    en: { title: "Wedding Muhurtham Dates", description: "Browse an indicative list of wedding muhurtham dates and times. Confirm details with a local practitioner before making arrangements." },
  },
  "/offline": {
    te: { title: "ఆఫ్‌లైన్", description: "ఈ పేజీ ప్రస్తుతం ఆఫ్‌లైన్‌లో అందుబాటులో లేదు." },
    en: { title: "You Are Offline", description: "This page is not currently available offline." },
  },
  "/pelli-choopulu": {
    te: { title: "పెళ్లి చూపుల మార్గదర్శిని", description: "మొదటి కుటుంబ పరిచయానికి ముందు, సమయంలో, తర్వాత అడగదగిన ప్రశ్నలు మరియు భద్రతా సూచనలు." },
    en: { title: "Pelli Choopulu Guide", description: "A practical guide to questions, boundaries, and safety before, during, and after a first family introduction." },
  },
  "/porutham": {
    te: { title: "జాతక పత్రం రివ్యూ", description: "యజమాని అప్‌లోడ్ చేసిన అసలైన జాతక పత్రానికి రివ్యూ స్టేటస్ మాత్రమే చూపిస్తాం. నక్షత్రాల ఆధారంగా స్కోరు కాదు, కల్పిత జాతక చక్రం కాదు, వివాహ తీర్పు కాదు." },
    en: { title: "Jathakam Review", description: "The profile owner uploads the real Jathakam document, and you see its review status. No score from stars alone, no invented chart, and no verdict on the marriage." },
  },
  "/pricing": {
    te: { title: "ధరలు మరియు ప్లాన్లు", description: "ప్లాన్లు, అందులో ఏమి ఉంటుందో చూడండి. ఉచిత నమోదుతో మొదటి 3 ఆసక్తి రిక్వెస్ట్‌లు ఉచితం; అదనపు సేవలు, స్పాన్సర్డ్ సేవలు వేరు." },
    en: { title: "Pricing & plans", description: "What each plan includes. Free registration includes the first 3 interest requests; add-ons and sponsored services are separate." },
  },
  "/privacy": {
    te: { title: "గోప్యతా విధానం", description: "మీరు అందించే వ్యక్తిగత సమాచారం, గోప్యతా ఎంపికలు మరియు డేటా నిర్వహణ గురించి చదవండి." },
    en: { title: "Privacy Policy", description: "Learn how personal information, privacy choices, and account data are handled." },
  },
  "/r": {
    te: { title: "రిఫరల్ లింక్", description: "Mana Vivaha రిఫరల్ సమాచారం." },
    en: { title: "Referral Link", description: "Referral information for Mana Vivaha." },
  },
  "/referral": {
    te: { title: "రిఫరల్ ప్రోగ్రామ్", description: "రిఫరల్ నిబంధనలు, స్టేటస్ మరియు అందుబాటులో ఉన్న సాధనాల గురించి చదవండి." },
    en: { title: "Referral Program", description: "Review referral terms, status, and available tools." },
  },
  "/referral/register": {
    te: { title: "రిఫరల్ ఖాతా నమోదు", description: "రిఫరల్ ఖాతాను సృష్టించడానికి వివరాలు సమర్పించండి." },
    en: { title: "Referral Account Registration", description: "Submit your details to create a referral account." },
  },
  "/refund": {
    te: { title: "రీఫండ్ మరియు రద్దు విధానం", description: "చెల్లింపులు, రద్దులు, రీఫండ్ రిక్వెస్ట్లు మరియు అర్హత నిబంధనలను రివ్యూ చేయండి." },
    en: { title: "Refund & Cancellation Policy", description: "Review payment, cancellation, refund-request, and eligibility terms." },
  },
  "/register": {
    te: { title: "ఉచిత సభ్యత్వ నమోదు", description: "మీ వివరాలతో సభ్యుల ప్రొఫైల్‌ను సృష్టించండి; ప్రొఫైల్ వివరాలు సభ్యులే అందిస్తారు." },
    en: { title: "Create a Member Profile", description: "Create a member profile with details you provide. Verification status is shown individually and does not verify every profile detail." },
  },
  "/requests": {
    te: { title: "రిక్వెస్ట్‌లు", description: "మీరు పంపిన మరియు అందుకున్న ఆసక్తి రిక్వెస్ట్లను నిర్వహించండి." },
    en: { title: "Interest Requests", description: "Review and manage the interest requests you have sent and received." },
  },
  "/safety": {
    te: { title: "భద్రత మరియు మోసాల నివారణ", description: "సందేహాస్పద ప్రవర్తనను గుర్తించడం, నివేదించడం మరియు వ్యక్తిగత భద్రత గురించి సూచనలు." },
    en: { title: "Safety & Fraud Prevention", description: "Guidance on recognizing and reporting suspicious behavior and protecting your personal information." },
  },
  "/search": {
    te: { title: "ప్రొఫైల్ ID వెతుకుడు", description: "మీకు తెలిసిన ప్రొఫైల్ IDతో సభ్యుల వివరాల కోసం వెతకండి." },
    en: { title: "Search by Profile ID", description: "Look up a member profile using a profile ID you already know." },
  },
  "/second-marriage": {
    te: { title: "మరొక వివాహం కోసం సంబంధాలు", description: "మరొక వివాహాన్ని పరిశీలిస్తున్న పెద్దల కోసం అందుబాటులో ఉన్న సభ్యుల ప్రొఫైళ్లు చూడండి." },
    en: { title: "Second Marriage Matches", description: "Browse available member-submitted profiles for adults considering a second marriage." },
  },
  "/spotlight": {
    te: { title: "స్పాన్సర్డ్ ప్రొఫైల్", description: "కాలపరిమితి గల స్పాన్సర్డ్ ప్రొఫైల్ ప్లేస్‌మెంట్‌కు దరఖాస్తు చేయండి. చెల్లింపు, ప్రొఫైల్ మరియు మీడియా రివ్యూ అవసరం." },
    en: { title: "Sponsored Profile Placement", description: "Apply for a time-limited sponsored profile placement. Payment and profile or media review are required; reach, responses, and matches are not guaranteed." },
  },
  "/stories": {
    te: { title: "సభ్యుల కథలు", description: "సభ్యులు పంచుకున్న అనుభవాలు. కథనాలు సమర్పణదారుల అభిప్రాయాలు మాత్రమే." },
    en: { title: "Member Stories", description: "Experiences shared by members. Stories reflect the submitters' own accounts." },
  },
  "/terms": {
    te: { title: "ఉపయోగ నిబంధనలు", description: "సేవ వినియోగం, సభ్యుల బాధ్యతలు, వేదిక పరిమితులు మరియు వివాద పరిష్కార నిబంధనలు." },
    en: { title: "Terms of Use", description: "Review service terms, member responsibilities, platform limitations, and dispute-resolution information." },
  },
  "/vendors": {
    te: { title: "వివాహ సేవల డైరెక్టరీ", description: "కేటరింగ్, ఫోటోగ్రఫీ, ఫంక్షన్ హాల్, డెకరేషన్, పండిత్, జ్యుయలరీ సహా 18 వివాహ సేవల విభాగాలు — తెలంగాణ మరియు ఆంధ్రప్రదేశ్." },
    en: { title: "Wedding Services Directory", description: "Browse 18 wedding service categories across Telangana and Andhra Pradesh: catering, photography, halls, decor, pandit, jewellery and more." },
  },
  /* /vendors while the directory has nothing in it. The eighteen-category line is a
     coverage claim, and the page now says in its own words that nothing is listed yet;
     the head - meta description and the CollectionPage description built from this same
     entry - must not contradict the body. The route picks between this and "/vendors" by
     the live count, so the eighteen-category copy returns on its own when a listing is. */
  "/vendors/empty": {
    te: { title: "మీ వివాహ సేవల వ్యాపారాన్ని జాబితా చేయండి", description: "కేటరింగ్, ఫోటోగ్రఫీ, ఫంక్షన్ హాల్, డెకరేషన్, పండిత్, జ్యుయలరీ — వివాహ సేవల వ్యాపారాల కోసం వేదిక. ఇంకా లిస్టింగ్‌లు లేవు; మీ వ్యాపారాన్ని సమర్పించండి." },
    en: { title: "List Your Wedding Business", description: "A place for wedding businesses to be listed - catering, photography, halls, decor, pandit, jewellery. No listings yet; submit yours for review." },
  },
  "/vendors/campaign": {
    te: { title: "వెండర్ ప్రకటన ప్రచారం", description: "వెండర్ ప్రచారం ప్రచార ఎంపికలను రివ్యూ చేయండి." },
    en: { title: "Vendor Advertising Campaign", description: "Review advertising campaign options for wedding-service vendors." },
  },
  "/vendors/kit": {
    te: { title: "వెండర్ ప్రచారం కిట్", description: "అధికారిక విక్రేతల కోసం ప్రచారం సాధనాలు." },
    en: { title: "Vendor Promotion Kit", description: "Promotion tools for authorized wedding-service vendors." },
  },
  "/vendors/register": {
    te: { title: "వెండర్ నమోదు", description: "మీ వివాహ సేవల వ్యాపారం, సేవల విభాగం, ప్రాంతం వివరాలు పంపండి. వివరాలను రివ్యూ చేసిన తర్వాత లిస్టింగ్ గురించి తెలుసుకోండి." },
    en: { title: "Vendor Registration", description: "Submit your wedding business, service category and location for review and learn how to list it in the Mana Vivaha directory." },
  },
  "/events": {
    te: { title: "సమాజ కార్యక్రమాలు & వివాహ బండిల్స్", description: "వెరిఫై చేసిన సమాజ కార్యక్రమాలు, వివాహ సేవల బండిల్స్ మరియు సమాజ పోర్టల్స్." },
    en: { title: "Community Events & Wedding Bundles", description: "Verified community events, wedding service bundles and association portals." },
  },
  "/saved-searches": {
    te: { title: "సేవ్ చేసిన వెతుకుడులు & అలర్ట్స్", description: "మీరు సేవ్ చేసిన వెతుకుడులు; సరిపోయే కొత్త ప్రొఫైల్ వచ్చినప్పుడు అలర్ట్." },
    en: { title: "Saved searches & alerts", description: "Your saved searches, with an alert when a matching profile arrives." },
  },
  "/shortlist": {
    te: { title: "నా షార్ట్‌లిస్ట్", description: "మీరు షార్ట్‌లిస్ట్ చేసిన ప్రొఫైళ్లు ఒకే చోట." },
    en: { title: "My shortlist", description: "The profiles you shortlisted, in one place." },
  },
  "/status": {
    te: { title: "సైట్ స్టేటస్", description: "ఏ సేవలు అందుబాటులో ఉన్నాయో, ఏవి నిలిచాయో చూపిస్తుంది." },
    en: { title: "Site status", description: "Which services are up, and which are paused." },
  },
  "/verify": {
    te: { title: "సెల్ఫీ రివ్యూ", description: "మీరు సమర్పించే సెల్ఫీ రివ్యూ కోసం పంపండి. ఇది గుర్తింపును లేదా ప్రొఫైల్‌లోని అన్ని వివరాలను నిర్ధారించదు." },
    en: { title: "Selfie Review", description: "Submit a selfie for review. This check does not establish identity or verify every profile detail." },
  },
};

export function getLocalizedPageMetadata(pathname: string, lang: Lang): { title: string; description: string } | null {
  const path = pathname.replace(/\/+$/, "") || "/";
  let copy = ROUTE_COPY[path]?.[lang];

  const articleMatch = path.match(/^\/blog\/([^/]+)$/);
  if (articleMatch) {
    const article = articleBySlug(decodeURIComponent(articleMatch[1]));
    if (article) {
      copy = lang === "en"
        ? { title: article.titleEn, description: article.descriptionEn }
        : { title: article.title, description: article.description };
    }
  }

  if (!copy && /^\/r\/[^/]+$/.test(path)) copy = ROUTE_COPY["/r"][lang];

  if (!copy) return null;
  const brand = lang === "en" ? "Mana Vivaha (మన వివాహ)" : "మన వివాహ (Mana Vivaha)";
  return { title: `${copy.title} | ${brand}`, description: copy.description };
}
