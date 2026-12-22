/**
 * The handful of site rules that show up in FAQs on several pages.
 *
 * One definition per rule, in both languages, so the pricing page, the
 * community landing pages and the tool pages can never drift apart — and so a
 * test can assert the wording stays honest everywhere it is used.
 */

export const FAQ_FACTS = Object.freeze({
  notVerified: {
    en: "Profile details are member-submitted and are not independently verified. A phone OTP, where it is used, only checks access to that phone — it does not verify a person's identity, caste, income or intent. Review details yourself and use the Report button on a profile.",
    te: "ప్రొఫైల్ వివరాలు సభ్యులు ఇచ్చినవి; స్వతంత్రంగా వెరిఫై చేయము. ఎక్కడైనా ఫోన్ OTP ఉంటే అది ఆ ఫోన్ యాక్సెస్‌ను మాత్రమే చూస్తుంది — వ్యక్తి గుర్తింపు, కులం, ఆదాయం లేదా ఉద్దేశాన్ని కన్ఫర్మ్ చేయదు. వివరాలను మీరే చెక్ చేసి, ప్రొఫైల్‌లోని ఫిర్యాదు బటన్ వాడండి.",
  },
  contact: {
    en: "Phone numbers are never shown publicly or in search results. After you send an interest request and the profile owner accepts it, contact details appear in the request you sent. We cannot guarantee the WhatsApp message arrives.",
    te: "ఫోన్ నంబర్లు పబ్లిక్‌గా గానీ వెతుకుడులో గానీ కనిపించవు. మీరు ఆసక్తి రిక్వెస్ట్ పంపి, ప్రొఫైల్ యజమాని అంగీకరించిన తర్వాత అంగీకరించిన రిక్వెస్ట్‌ల ఖాతా పేజీల్లో సంప్రదింపు వివరాలు కనిపిస్తాయి. WhatsApp నోటిఫికేషన్ చేరుతుందని హామీ లేదు.",
  },
  cost: {
    en: "Registration is free and includes the first 3 interest requests. Paid plans and their prices are listed on the pricing page; paid checkout has not opened yet, so those prices are reference only. One credit is used per request; add-ons are priced separately.",
    te: "రిజిస్టర్ ఉచితం, మొదటి 3 ఆసక్తి రిక్వెస్ట్‌లు ఉచితం. పెయిడ్ ప్లాన్లు, వాటి ధరలు ధరల పేజీలో ఉన్నాయి; చెల్లింపు ఇంకా తెరవలేదు కాబట్టి ఆ ధరలు సూచన కోసం మాత్రమే. ఒక రిక్వెస్ట్‌కు ఒక క్రెడిట్; అదనపు సేవల ధరలు విడిగా ఉంటాయి.",
  },
  guarantee: {
    en: "No. This is an introduction platform: you review member-submitted details and send interest. Marriages are arranged by families, not by the site, and no match, score or listing guarantees an outcome.",
    te: "కాదు. ఇది పరిచయ ప్లాట్‌ఫారమ్: సభ్యులు ఇచ్చిన వివరాలు చూసి మీరు ఆసక్తి రిక్వెస్ట్ పంపుతారు. వివాహాలు కుటుంబాలు నిర్ణయిస్తాయి, సైట్ కాదు; ఏ మ్యాచ్, స్కోరు లేదా జాబితా కూడా ఫలితానికి హామీ కాదు.",
  },
  noChat: {
    en: "There is no chat between members; the help chat answers from approved information and cannot message a member. An interest notification may not arrive. Owner acceptance grants contact access in the request you sent; a decline returns one request credit once, not a cash refund.",
    te: "సభ్యుల మధ్య చాట్ లేదు; సహాయం కోసం ఉన్న chat అధికారిక సమాచారం నుంచి మాత్రమే సమాధానం ఇస్తుంది, మరొక సభ్యుడికి సందేశం పంపదు. ఆసక్తి రిక్వెస్ట్ నోటిఫికేషన్ చేరుతుందని హామీ లేదు. ప్రొఫైల్ యజమాని అంగీకరించిన తర్వాత ఆమోదించిన రిక్వెస్ట్‌ల ఖాతా పేజీల్లో సంప్రదింపు వివరాలు కనిపిస్తాయి; తిరస్కరిస్తే 1 రిక్వెస్ట్ క్రెడిట్ ఒకసారి తిరిగి వస్తుంది, నగదు రీఫండ్ కాదు.",
  },
  report: {
    en: "Use the Report button on the profile. Reports are reviewed, but there is no fixed action time and no 100% safety guarantee — profiles that cross a report threshold can be temporarily auto-flagged or hidden while they are checked.",
    te: "ప్రొఫైల్‌లోని ఫిర్యాదు బటన్ వాడండి. ప్రతి ఫిర్యాదును రివ్యూ చేస్తాం కానీ స్పందన సమయం ఖాయం కాదు, 100% భద్రతా హామీ లేదు; కొన్ని ఫిర్యాదులు ఒక పరిమితి దాటితే ప్రొఫైల్ తాత్కాలికంగా ఆటో-ఫ్లాగ్ అవ్వవచ్చు లేదా దాచేయవచ్చు.",
  },
  safety: {
    en: "Meet in a public place, tell a family member, and never pay anyone who promises a match. Nothing on this site proves identity, and no outcome is guaranteed.",
    te: "బహిరంగ ప్రదేశంలో కలవండి, కుటుంబ సభ్యుడికి చెప్పండి, మరియు సంబంధం ఖాయం అని చెప్పే వారికి డబ్బు చెల్లించవద్దు. ఈ సైట్‌లో ఏదీ ఐడీని నిరూపించదు; ఫలితానికి హామీ లేదు.",
  },
});

/**
 * One rule in the reader's language.
 * @param {keyof typeof FAQ_FACTS} key
 * @param {boolean} te
 */
export function fact(key, te = false) {
  const rule = FAQ_FACTS[key];
  if (!rule) return "";
  return te ? rule.te : rule.en;
}
