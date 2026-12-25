/**
 * MANA VIVAHA — COMPREHENSIVE TELUGU MATRIMONIAL TAXONOMY 💍
 * ==========================================================
 * Telangana and Andhra Pradesh district choices, plus common NRI locations
 * Curated community labels and optional sub-community choices (not exhaustive)
 * 27 Vedic Nakshatras & 12 Rasis with Telugu + English Side-by-Side
 * Categorized Educations, Work Types & Granular ₹1L - ₹1Cr+ Salary Brackets
 *
 * ⚠️ WHAT THIS FILE IS ONE OF: FOUR PLACES ANSWER "WHAT IS THIS COMMUNITY CALLED IN
 * TELUGU", AND THEY DO NOT AGREE TODAY. Before adding a fifth answer, read this list:
 *
 *   1. the community label table CASTE_TELUGU is built from - this file today, a
 *      separate caste-names module after PR 503. The registration and display labels.
 *   2. backend/channel_content.py CASTE_TELUGU - 55 labels, used by the share cards
 *      and by the channel copy.
 *   3. channels.ts, generated from backend/channels_config.py - 76 L3_CASTE channels
 *      = 38 communities x 2 sides. This registry, not any label map, decides which
 *      community pages exist.
 *   4. the share-card routes in backend/main.py - they read the labels in 2.
 *
 * The consequence, measured on 19 Dec 2026: of the 38 communities that have a hub
 * page, the backend map can name 27 and the other 11 fall back to the site share card.
 * Those 11 are a key-mapping question (boya_valmiki against boya, and so on) rather
 * than a spelling question, and three of them - north_indian, other_states,
 * neighbour_south - are regions of convenience that should keep the site card.
 *
 * The fix is one map that the registry reads from, with the rest deriving from it. It
 * touches registration, search filters, the channel registry and the share cards, so
 * it is a piece of work rather than a patch, and it is recorded rather than started.
 */

// =========================================================================
// 🕉️ 27 VEDIC NAKSHATRAS — TELUGU + ENGLISH
// =========================================================================
export interface NakshatraItem {
  te: string;
  en: string;
  display: string;
  rulingPlanet?: string;
}

export const NAKSHATRAS: NakshatraItem[] = [
  { te: "అశ్విని", en: "Ashwini", display: "అశ్విని (Ashwini)", rulingPlanet: "Ketu" },
  { te: "భరణి", en: "Bharani", display: "భరణి (Bharani)", rulingPlanet: "Venus" },
  { te: "కృత్తిక", en: "Krittika", display: "కృత్తిక (Krittika)", rulingPlanet: "Sun" },
  { te: "రోహిణి", en: "Rohini", display: "రోహిణి (Rohini)", rulingPlanet: "Moon" },
  { te: "మృగశిర", en: "Mrigasira", display: "మృగశిర (Mrigasira)", rulingPlanet: "Mars" },
  { te: "ఆరుద్ర", en: "Ardra", display: "ఆరుద్ర (Ardra)", rulingPlanet: "Rahu" },
  { te: "పునర్వసు", en: "Punarvasu", display: "పునర్వసు (Punarvasu)", rulingPlanet: "Jupiter" },
  { te: "పుష్యమి", en: "Pushya", display: "పుష్యమి (Pushya)", rulingPlanet: "Saturn" },
  { te: "ఆశ్లేష", en: "Ashlesha", display: "ఆశ్లేష (Ashlesha)", rulingPlanet: "Mercury" },
  { te: "మఘ", en: "Magha", display: "మఘ (Magha)", rulingPlanet: "Ketu" },
  { te: "పూర్వ ఫల్గుణి / పుబ్బ", en: "Pubba", display: "పూర్వ ఫల్గుణి / పుబ్బ (Pubba)", rulingPlanet: "Venus" },
  { te: "ఉత్తర ఫల్గుణి / ఉత్తర", en: "Uttara", display: "ఉత్తర ఫల్గుణి (Uttara)", rulingPlanet: "Sun" },
  { te: "హస్త", en: "Hasta", display: "హస్త (Hasta)", rulingPlanet: "Moon" },
  { te: "చిత్ర", en: "Chitra", display: "చిత్ర (Chitra)", rulingPlanet: "Mars" },
  { te: "స్వాతి", en: "Swati", display: "స్వాతి (Swati)", rulingPlanet: "Rahu" },
  { te: "విశాఖ", en: "Vishakha", display: "విశాఖ (Vishakha)", rulingPlanet: "Jupiter" },
  { te: "అనూరాధ", en: "Anuradha", display: "అనూరాధ (Anuradha)", rulingPlanet: "Saturn" },
  { te: "జ్యేష్ఠ", en: "Jyeshtha", display: "జ్యేష్ఠ (Jyeshtha)", rulingPlanet: "Mercury" },
  { te: "మూల", en: "Moola", display: "మూల (Moola)", rulingPlanet: "Ketu" },
  { te: "పూర్వాషాఢ", en: "Purvashadha", display: "పూర్వాషాఢ (Purvashadha)", rulingPlanet: "Venus" },
  { te: "ఉత్తరాషాఢ", en: "Uttarashadha", display: "ఉత్తరాషాఢ (Uttarashadha)", rulingPlanet: "Sun" },
  { te: "శ్రవణం", en: "Shravana", display: "శ్రవణం (Shravana)", rulingPlanet: "Moon" },
  { te: "ధనిష్ఠ", en: "Dhanishta", display: "ధనిష్ఠ (Dhanishta)", rulingPlanet: "Mars" },
  { te: "శతభిషం", en: "Shatabhisha", display: "శతభిషం (Shatabhisha)", rulingPlanet: "Rahu" },
  { te: "పూర్వాభాద్ర", en: "Purvabhadra", display: "పూర్వాభాద్ర (Purvabhadra)", rulingPlanet: "Jupiter" },
  { te: "ఉత్తరాభాద్ర", en: "Uttarabhadra", display: "ఉత్తరాభాద్ర (Uttarabhadra)", rulingPlanet: "Saturn" },
  { te: "రేవతి", en: "Revati", display: "రేవతి (Revati)", rulingPlanet: "Mercury" },
];

export const NAK_TO_RASI: Record<string, string> = (() => {
  const map: Record<string, string> = {};
  const rasiOrder = ["Mesha", "Vrishabha", "Mithuna", "Karkataka", "Simha", "Kanya",
    "Tula", "Vrishchika", "Dhanu", "Makara", "Kumbha", "Meena"];
  const idx = [0, 0, 1, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 11];
  NAKSHATRAS.forEach((n, i) => { map[n.en] = rasiOrder[idx[i]]; });
  return map;
})();

// =========================================================================
// 🌙 12 RASIS (VEDIC MOON SIGNS) — TELUGU + ENGLISH
// =========================================================================
export interface RasiItem {
  te: string;
  en: string;
  western: string;
  display: string;
}

export const RASIS: RasiItem[] = [
  { te: "మేషం", en: "Mesha", western: "Aries", display: "మేషం (Mesha / Aries)" },
  { te: "వృషభం", en: "Vrishabha", western: "Taurus", display: "వృషభం (Vrishabha / Taurus)" },
  { te: "మిథునం", en: "Mithuna", western: "Gemini", display: "మిథునం (Mithuna / Gemini)" },
  { te: "కర్కాటకం", en: "Karkataka", western: "Cancer", display: "కర్కాటకం (Karkataka / Cancer)" },
  { te: "సింహం", en: "Simha", western: "Leo", display: "సింహం (Simha / Leo)" },
  { te: "కన్య", en: "Kanya", western: "Virgo", display: "కన్య (Kanya / Virgo)" },
  { te: "తుల", en: "Tula", western: "Libra", display: "తుల (Tula / Libra)" },
  { te: "వృశ్చికం", en: "Vrishchika", western: "Scorpio", display: "వృశ్చికం (Vrishchika / Scorpio)" },
  { te: "ధనుస్సు", en: "Dhanu", western: "Sagittarius", display: "ధనుస్సు (Dhanu / Sagittarius)" },
  { te: "మకరం", en: "Makara", western: "Capricorn", display: "మకరం (Makara / Capricorn)" },
  { te: "కుంభం", en: "Kumbha", western: "Aquarius", display: "కుంభం (Kumbha / Aquarius)" },
  { te: "మీనం", en: "Meena", western: "Pisces", display: "మీనం (Meena / Pisces)" },
];

// =========================================================================
// 🏛️ TELANGANA DISTRICT OPTIONS (తెలంగాణ జిల్లాలు)
// =========================================================================
export interface DistrictDetail {
  en: string;
  te: string;
  display: string;
  state: "TS" | "AP" | "Other";
}

/** Case-insensitive A–Z order with case-insensitive duplicate removal. */
export function sortUniqueOptions(values: readonly string[]): string[] {
  const unique = new Map<string, string>();
  values.forEach((value) => {
    const label = String(value || "").trim();
    const key = label.toLocaleLowerCase("en");
    if (label && !unique.has(key)) unique.set(key, label);
  });
  return [...unique.values()].sort((a, b) => a.localeCompare(b, "en", { sensitivity: "base" }));
}

function sortDirectoryByEnglish<T extends { en: string }>(items: readonly T[]): T[] {
  return [...items].sort((a, b) => a.en.localeCompare(b.en, "en", { sensitivity: "base" }));
}

export const OTHER_COMMUNITY_OPTION = "Other / self-described";

export const TS_DISTRICTS_DETAILED: DistrictDetail[] = sortDirectoryByEnglish([
  { en: "Adilabad", te: "ఆదిలాబాద్", display: "ఆదిలాబాద్ (Adilabad)", state: "TS" },
  { en: "Bhadradri Kothagudem", te: "భద్రాద్రి కొత్తగూడెం", display: "భద్రాద్రి కొత్తగూడెం (Bhadradri Kothagudem)", state: "TS" },
  { en: "Hanamkonda", te: "హనుమకొండ", display: "హనుమకొండ (Hanamkonda)", state: "TS" },
  { en: "Hyderabad", te: "హైదరాబాద్", display: "హైదరాబాద్ (Hyderabad)", state: "TS" },
  { en: "Jagtial", te: "జగిత్యాల", display: "జగిత్యాల (Jagtial)", state: "TS" },
  { en: "Jangaon", te: "జనగామ", display: "జనగామ (Jangaon)", state: "TS" },
  { en: "Jayashankar Bhupalpally", te: "జయశంకర్ భూపాలపల్లి", display: "జయశంకర్ భూపాలపల్లి (Jayashankar Bhupalpally)", state: "TS" },
  { en: "Jogulamba Gadwal", te: "జోగులాంబ గద్వాల", display: "జోగులాంబ గద్వాల (Jogulamba Gadwal)", state: "TS" },
  { en: "Kamareddy", te: "కామారెడ్డి", display: "కామారెడ్డి (Kamareddy)", state: "TS" },
  { en: "Karimnagar", te: "కరీంనగర్", display: "కరీంనగర్ (Karimnagar)", state: "TS" },
  { en: "Khammam", te: "ఖమ్మం", display: "ఖమ్మం (Khammam)", state: "TS" },
  { en: "Kumuram Bheem Asifabad", te: "కుమురం భీమ్ ఆసిఫాబాద్", display: "కుమురం భీమ్ ఆసిఫాబాద్ (Kumuram Bheem)", state: "TS" },
  { en: "Mahabubabad", te: "మహబూబాబాద్", display: "మహబూబాబాద్ (Mahabubabad)", state: "TS" },
  { en: "Mahabubnagar", te: "మహబూబ్‌నగర్", display: "మహబూబ్‌నగర్ (Mahabubnagar)", state: "TS" },
  { en: "Mancherial", te: "మంచిర్యాల", display: "మంచిర్యాల (Mancherial)", state: "TS" },
  { en: "Medak", te: "మెదక్", display: "మెదక్ (Medak)", state: "TS" },
  { en: "Medchal-Malkajgiri", te: "మేడ్చల్-మల్కాజ్‌గిరి", display: "మేడ్చల్-మల్కాజ్‌గిరి (Medchal)", state: "TS" },
  { en: "Mulugu", te: "ములుగు", display: "ములుగు (Mulugu)", state: "TS" },
  { en: "Nagarkurnool", te: "నాగర్‌కర్నూల్", display: "నాగర్‌కర్నూల్ (Nagarkurnool)", state: "TS" },
  { en: "Nalgonda", te: "నల్గొండ", display: "నల్గొండ (Nalgonda)", state: "TS" },
  { en: "Narayanpet", te: "నారాయణపేట", display: "నారాయణపేట (Narayanpet)", state: "TS" },
  { en: "Nirmal", te: "నిర్మల్", display: "నిర్మల్ (Nirmal)", state: "TS" },
  { en: "Nizamabad", te: "నిజామాబాద్", display: "నిజామాబాద్ (Nizamabad)", state: "TS" },
  { en: "Peddapalli", te: "పెద్దపల్లి", display: "పెద్దపల్లి (Peddapalli)", state: "TS" },
  { en: "Rajanna Sircilla", te: "రాజన్న సిరిసిల్ల", display: "రాజన్న సిరిసిల్ల (Rajanna Sircilla)", state: "TS" },
  { en: "Rangareddy", te: "రంగారెడ్డి", display: "రంగారెడ్డి (Rangareddy)", state: "TS" },
  { en: "Sangareddy", te: "సంగారెడ్డి", display: "సంగారెడ్డి (Sangareddy)", state: "TS" },
  { en: "Siddipet", te: "సిద్దిపేట", display: "సిద్దిపేట (Siddipet)", state: "TS" },
  { en: "Suryapet", te: "సూర్యాపేట", display: "సూర్యాపేట (Suryapet)", state: "TS" },
  { en: "Vikarabad", te: "వికారాబాద్", display: "వికారాబాద్ (Vikarabad)", state: "TS" },
  { en: "Wanaparthy", te: "వనపర్తి", display: "వనపర్తి (Wanaparthy)", state: "TS" },
  { en: "Warangal", te: "వరంగల్", display: "వరంగల్ (Warangal)", state: "TS" },
  { en: "Yadadri Bhuvanagiri", te: "యాదాద్రి భువనగిరి", display: "యాదాద్రి భువనగిరి (Yadadri Bhuvanagiri)", state: "TS" },
]);

export const TS_DISTRICTS: string[] = sortUniqueOptions(TS_DISTRICTS_DETAILED.map((d) => d.en));

// =========================================================================
// 🌊 ANDHRA PRADESH DISTRICT OPTIONS (ఆంధ్రప్రదేశ్ జిల్లాలు)
// =========================================================================
export const AP_DISTRICTS_DETAILED: DistrictDetail[] = sortDirectoryByEnglish([
  { en: "Alluri Sitharama Raju", te: "అల్లూరి సీతారామరాజు", display: "అల్లూరి సీతారామరాజు (Alluri Sitharama Raju)", state: "AP" },
  { en: "Anakapalli", te: "అనకాపల్లి", display: "అనకాపల్లి (Anakapalli)", state: "AP" },
  { en: "Ananthapuramu", te: "అనంతపురం", display: "అనంతపురం (Ananthapuramu)", state: "AP" },
  { en: "Annamayya", te: "అన్నమయ్య", display: "అన్నమయ్య (Annamayya / Rayachoti)", state: "AP" },
  { en: "Bapatla", te: "బాపట్ల", display: "బాపట్ల (Bapatla)", state: "AP" },
  { en: "Chittoor", te: "చిత్తూరు", display: "చిత్తూరు (Chittoor)", state: "AP" },
  { en: "Dr. B.R. Ambedkar Konaseema", te: "కోనసీమ", display: "కోనసీమ (Dr. BR Ambedkar Konaseema)", state: "AP" },
  { en: "East Godavari", te: "తూర్పు గోదావరి (రాజమండ్రి)", display: "తూర్పు గోదావరి (East Godavari / Rajahmundry)", state: "AP" },
  { en: "Eluru", te: "ఏలూరు", display: "ఏలూరు (Eluru)", state: "AP" },
  { en: "Guntur", te: "గుంటూరు", display: "గుంటూరు (Guntur)", state: "AP" },
  { en: "Kakinada", te: "కాకినాడ", display: "కాకినాడ (Kakinada)", state: "AP" },
  { en: "Krishna", te: "కృష్ణా (మచిలీపట్నం)", display: "కృష్ణా (Krishna / Machilipatnam)", state: "AP" },
  { en: "Kurnool", te: "కర్నూలు", display: "కర్నూలు (Kurnool)", state: "AP" },
  { en: "Markapuram", te: "మార్కాపురం", display: "మార్కాపురం (Markapuram)", state: "AP" },
  { en: "Nandyal", te: "నంద్యాల", display: "నంద్యాల (Nandyal)", state: "AP" },
  { en: "NTR", te: "ఎన్టీఆర్ (విజయవాడ)", display: "ఎన్టీఆర్ (NTR / Vijayawada)", state: "AP" },
  { en: "Palnadu", te: "పల్నాడు (నరసరావుపేట)", display: "పల్నాడు (Palnadu / Narasaraopet)", state: "AP" },
  { en: "Parvathipuram Manyam", te: "పార్వతీపురం మన్యం", display: "పార్వతీపురం మన్యం (Parvathipuram Manyam)", state: "AP" },
  { en: "Polavaram", te: "పోలవరం", display: "పోలవరం (Polavaram)", state: "AP" },
  { en: "Prakasam", te: "ప్రకాశం (ఒంగోలు)", display: "ప్రకాశం (Prakasam / Ongole)", state: "AP" },
  { en: "Sri Potti Sriramulu Nellore", te: "నెల్లూరు", display: "నెల్లూరు (SPS Nellore)", state: "AP" },
  { en: "Sri Sathya Sai", te: "శ్రీ సత్యసాయి (పుట్టపర్తి)", display: "శ్రీ సత్యసాయి (Sri Sathya Sai / Puttaparthi)", state: "AP" },
  { en: "Srikakulam", te: "శ్రీకాకుళం", display: "శ్రీకాకుళం (Srikakulam)", state: "AP" },
  { en: "Tirupati", te: "తిరుపతి", display: "తిరుపతి (Tirupati)", state: "AP" },
  { en: "Visakhapatnam", te: "విశాఖపట్నం", display: "విశాఖపట్నం (Visakhapatnam)", state: "AP" },
  { en: "Vizianagaram", te: "విజయనగరం", display: "విజయనగరం (Vizianagaram)", state: "AP" },
  { en: "West Godavari", te: "పశ్చిమ గోదావరి (భీమవరం)", display: "పశ్చిమ గోదావరి (West Godavari / Bhimavaram)", state: "AP" },
  { en: "YSR Kadapa", te: "వైఎస్సార్ కడప", display: "వైఎస్సార్ కడప (YSR Kadapa)", state: "AP" },
]);

export const AP_DISTRICTS: string[] = sortUniqueOptions(AP_DISTRICTS_DETAILED.map((d) => d.en));

// =========================================================================
// ✈️ NRI COUNTRIES & OTHER REGIONS (ప్రధాన విదేశాలు & ఇతర రాష్ట్రాలు)
// =========================================================================
export interface CountryDetail {
  code: string;
  en: string;
  te: string;
  display: string;
  flag: string;
}

export const NRI_COUNTRIES: CountryDetail[] = sortDirectoryByEnglish([
  { code: "USA", en: "USA / United States", te: "అమెరికా (USA)", display: "🇺🇸 USA / United States (అమెరికా)", flag: "🇺🇸" },
  { code: "UK", en: "United Kingdom (UK)", te: "యునైటెడ్ కింగ్‌డమ్ (UK / బ్రిటన్)", display: "🇬🇧 UK / United Kingdom (బ్రిటన్)", flag: "🇬🇧" },
  { code: "AUS", en: "Australia", te: "ఆస్ట్రేలియా (Australia)", display: "🇦🇺 Australia (ఆస్ట్రేలియా)", flag: "🇦🇺" },
  { code: "CAN", en: "Canada", te: "కెనడా (Canada)", display: "🇨🇦 Canada (కెనడా)", flag: "🇨🇦" },
  { code: "DEU", en: "Germany", te: "జర్మనీ (Germany)", display: "🇩🇪 Germany (జర్మనీ)", flag: "🇩🇪" },
  { code: "UAE", en: "UAE / Dubai", te: "దుబాయ్ / యు.ఎ.ఇ (Dubai / UAE)", display: "🇦🇪 UAE / Dubai (దుబాయ్ / ఎమిరేట్స్)", flag: "🇦🇪" },
  { code: "SGP", en: "Singapore", te: "సింగపూర్ (Singapore)", display: "🇸🇬 Singapore (సింగపూర్)", flag: "🇸🇬" },
  { code: "SAU", en: "Saudi Arabia", te: "సౌదీ అరేబియా (Saudi Arabia)", display: "🇸🇦 Saudi Arabia (సౌదీ అరేబియా)", flag: "🇸🇦" },
  { code: "QAT", en: "Qatar", te: "ఖతార్ (Qatar)", display: "🇶🇦 Qatar (ఖతార్)", flag: "🇶🇦" },
  { code: "KWT", en: "Kuwait", te: "కువైట్ (Kuwait)", display: "🇰🇼 Kuwait (కువైట్)", flag: "🇰🇼" },
  { code: "OMN", en: "Oman", te: "ఒమన్ (Oman)", display: "🇴🇲 Oman (ఒమన్)", flag: "🇴🇲" },
  { code: "BHR", en: "Bahrain", te: "బహ్రెయిన్ (Bahrain)", display: "🇧🇭 Bahrain (బహ్రెయిన్)", flag: "🇧🇭" },
  { code: "MYS", en: "Malaysia", te: "మలేషియా (Malaysia)", display: "🇲🇾 Malaysia (మలేషియా)", flag: "🇲🇾" },
  { code: "IRL", en: "Ireland", te: "ఐర్లాండ్ (Ireland)", display: "🇮🇪 Ireland (ఐర్లాండ్)", flag: "🇮🇪" },
  { code: "NZL", en: "New Zealand", te: "న్యూజిలాండ్ (New Zealand)", display: "🇳🇿 New Zealand (న్యూజిలాండ్)", flag: "🇳🇿" },
  { code: "NLD", en: "Netherlands", te: "నెదర్లాండ్స్ (Netherlands)", display: "🇳🇱 Netherlands (నెదర్లాండ్స్)", flag: "🇳🇱" },
  { code: "CHE", en: "Switzerland & Europe", te: "స్విట్జర్లాండ్ & యూరప్", display: "🇨🇭 Switzerland / Europe (స్విస్)", flag: "🇨🇭" },
  { code: "JPN", en: "Japan", te: "జపాన్ (Japan)", display: "🇯🇵 Japan (జపాన్)", flag: "🇯🇵" },
  { code: "FRA", en: "France", te: "ఫ్రాన్స్ (France)", display: "🇫🇷 France (ఫ్రాన్స్)", flag: "🇫🇷" },
  { code: "SWE", en: "Sweden & Nordics", te: "స్వీడన్ & నార్డిక్స్", display: "🇸🇪 Sweden / Nordics (నార్డిక్స్)", flag: "🇸🇪" },
  { code: "ZAF", en: "South Africa", te: "దక్షిణాఫ్రికా (South Africa)", display: "🇿🇦 South Africa (దక్షిణాఫ్రికా)", flag: "🇿🇦" },
  { code: "OTH", en: "Other Country", te: "ఇతర విదేశాలు (Other International)", display: "🌐 Other International (ఇతర దేశాలు)", flag: "🌐" },
]);

export const OTHER_INDIAN_STATES: DistrictDetail[] = sortDirectoryByEnglish([
  { en: "Bangalore / Karnataka", te: "బెంగళూరు / కర్ణాటక", display: "బెంగళూరు (Bangalore / Karnataka)", state: "Other" },
  { en: "Chennai / Tamil Nadu", te: "చెన్నై / తమిళనాడు", display: "చెన్నై (Chennai / Tamil Nadu)", state: "Other" },
  { en: "Delhi / NCR", te: "ఢిల్లీ / ఎన్‌సీఆర్", display: "ఢిల్లీ / NCR (Delhi)", state: "Other" },
  { en: "Gujarat", te: "గుజరాత్", display: "గుజరాత్ (Gujarat)", state: "Other" },
  { en: "Kerala", te: "కేరళ", display: "కేరళ (Kerala)", state: "Other" },
  { en: "Mumbai / Maharashtra", te: "ముంబై / మహారాష్ట్ర", display: "ముంబై / పూణే (Mumbai / Pune)", state: "Other" },
  { en: "Odisha", te: "ఒడిశా", display: "ఒడిశా (Odisha)", state: "Other" },
  { en: "Other Indian State", te: "ఇతర భారత రాష్ట్రాలు", display: "భారతదేశంలోని ఇతర రాష్ట్రాలు (Other States)", state: "Other" },
]);

export const OTHER_LOCATIONS: DistrictDetail[] = sortDirectoryByEnglish([
  ...NRI_COUNTRIES.map((c) => ({
    en: c.en,
    te: c.te,
    display: c.display,
    state: "Other" as const,
  })),
  ...OTHER_INDIAN_STATES,
]);

export const DISTRICTS_BY_STATE: Record<string, string[]> = {
  TS: TS_DISTRICTS,
  AP: AP_DISTRICTS,
};

export const DISTRICT_TELUGU: Record<string, string> = (() => {
  const map: Record<string, string> = {
    "Vijayawada (NTR)": "విజయవాడ",
    // The short names the campaign district picker and vendor pages use. Each is
    // the ordinary Telugu name of that place, so it maps to itself rather than to
    // the district that contains it.
    "Vijayawada": "విజయవాడ",
    "Medchal": "మెడ్చల్",
    "Rajahmundry": "రాజమండ్రి",
    "Bhimavaram": "భీమవరం",
    "Ongole": "ఒంగోలు",
    "Machilipatnam": "మచిలీపట్నం",
    "Nellore": "నెల్లూరు",
    "Kadapa": "కడప",
    "Anantapur": "అనంతపురం",
  };
  TS_DISTRICTS_DETAILED.forEach((d) => { map[d.en] = d.te; });
  AP_DISTRICTS_DETAILED.forEach((d) => { map[d.en] = d.te; });
  OTHER_LOCATIONS.forEach((d) => { map[d.en] = d.te; });
  return map;
})();

// =========================================================================
// 💼 WORK TYPES & PROFESSION SECTORS (వృత్తి / ఉద్యోగ రకం)
// =========================================================================
export interface WorkTypeItem {
  id: string;
  en: string;
  te: string;
  display: string;
  icon: string;
}

export const WORK_TYPES_DETAILED: WorkTypeItem[] = [
  { id: "Software", en: "Software / IT / Tech", te: "సాఫ్ట్‌వేర్ / ఐటీ రంగం", display: "💻 సాఫ్ట్‌వేర్ / IT (Software / Tech)", icon: "💻" },
  { id: "Government", en: "Govt / Public Sector / PSU", te: "గవర్నమెంట్ ఉద్యోగం (Govt Job)", display: "🏛️ ప్రభుత్వ ఉద్యోగం (Govt / PSU)", icon: "🏛️" },
  { id: "Doctor", en: "Doctor / Healthcare / Medical", te: "డాక్టర్ / వైద్యరంగం (Healthcare)", display: "🩺 డాక్టర్ / వైద్యం (Doctor / Medical)", icon: "🩺" },
  { id: "Business", en: "Business / Entrepreneur", te: "వ్యాపారం / బిజినెస్ / సొంత సంస్థ", display: "🏪 వ్యాపారం (Business / Owner)", icon: "🏪" },
  { id: "Banking", en: "Banking / Financial Services", te: "బ్యాంకింగ్ / ఫైనాన్స్ రంగం", display: "🏦 బ్యాంకింగ్ / ఫైనాన్స్ (Banking)", icon: "🏦" },
  { id: "NRI", en: "NRI / Working Abroad", te: "ఎన్ఆర్ఐ / విదేశీ ఉద్యోగం", display: "✈️ విదేశీ ఉద్యోగం (NRI / Abroad)", icon: "✈️" },
  { id: "Teaching", en: "Teacher / Lecturer / Professor", te: "బోధన / ప్రొఫెసర్ / లెక్చరర్", display: "📚 బోధన / లెక్చరర్ (Teaching)", icon: "📚" },
  { id: "Defence", en: "Civil Services / Defense / Police", te: "సివిల్స్ / రక్షణ దళాలు / పోలీస్", display: "🇮🇳 సివిల్స్ / పోలీస్ / రక్షణ", icon: "🇮🇳" },
  { id: "Lawyer", en: "Legal / Lawyer / Advocate", te: "న్యాయవాది / లీగల్ ప్రాక్టీస్", display: "⚖️ లాయర్ / న్యాయవాది (Legal)", icon: "⚖️" },
  { id: "Agriculture", en: "Agriculture / Farm Owner", te: "వ్యవసాయం / వ్యవసాయదారుడు", display: "🌾 వ్యవసాయం (Agriculture)", icon: "🌾" },
  { id: "Private", en: "Private Corporate / MNC", te: "ప్రైవేట్ కంపెనీ / కార్పొరేట్", display: "🏢 ప్రైవేట్ ఉద్యోగం (Private Sector)", icon: "🏢" },
  { id: "Self Employed", en: "Self Employed / Consultant", te: "స్వయం ఉపాధి / కన్సల్టెంట్", display: "💼 స్వయం ఉపాధి (Self Employed)", icon: "💼" },
  { id: "Student", en: "Student / Preparing for Exams", te: "చదువుకుంటున్నారు / పోటీ పరీక్షలు", display: "🎓 విద్యార్థి / స్టూడెంట్ (Student)", icon: "🎓" },
  { id: "Not Working", en: "Homemaker / Not Working", te: "గృహిణి / ఇప్పుడు చేయడం లేదు", display: "🏡 గృహిణి (Homemaker / None)", icon: "🏡" },
];

export const WORK_TYPES: string[] = WORK_TYPES_DETAILED.map((w) => w.en);

/**
 * 👩 "Housewife / గృహిణి" describes a woman's work, so it is offered only on
 * Bride profiles. A Groom must never be asked to pick it — and a search for a
 * Groom must never offer it as a filter that can only return zero profiles.
 */
const HOMEMAKER_TERMS = ["housewife", "homemaker", "గృహిణి"];

export function isHomemakerOccupation(value?: string | null): boolean {
  const text = String(value || "").toLowerCase();
  return HOMEMAKER_TERMS.some((term) => text.includes(term));
}

/** True when the profile being created/edited is a groom's. */
export function isGroomGender(gender?: string | null): boolean {
  return String(gender || "").trim().toLowerCase() === "groom";
}

/** Occupation list with the homemaker option removed for grooms. */
export function occupationsForGender(gender?: string | null): string[] {
  return isGroomGender(gender) ? JOBS.filter((job) => !isHomemakerOccupation(job)) : JOBS;
}

/**
 * Work sectors for a profile. For grooms the "Homemaker / Not Working" sector is
 * replaced by a plain "Not Working / Looking for Job" option, so nobody has to
 * pick a label that does not describe them.
 */
export const GROOM_NOT_WORKING: WorkTypeItem = {
  id: "NotWorkingGroom",
  en: "Not Working / Looking for Job",
  te: "ఇప్పుడు పని చేయడం లేదు / ఉద్యోగం వెతుకుతున్నారు",
  display: "🧾 ప్రస్తుతం పని లేదు (Not Working)",
  icon: "🧾",
};

export function workTypesForGender(gender?: string | null): WorkTypeItem[] {
  if (!isGroomGender(gender)) return WORK_TYPES_DETAILED;
  return WORK_TYPES_DETAILED.filter((item) => !isHomemakerOccupation(item.en)).concat([GROOM_NOT_WORKING]);
}

export const WORK_TYPE_TELUGU: Record<string, string> = (() => {
  const map: Record<string, string> = {};
  WORK_TYPES_DETAILED.forEach((w) => {
    map[w.en] = w.te;
    map[w.id] = w.te;
  });
  return map;
})();

/** Filter values the work-type list adds that are not entries in WORK_TYPES_DETAILED.
 *  "Not Working / Student" is one option in the filter, and it has no entry of its own in
 *  the detailed list, which is why it used to be handled by a special case at one call
 *  site and not at the other. */
export const WORK_TYPE_FILTER_EXTRA: Record<string, string> = {
  "Not Working / Student": "పని చేయడం లేదు / విద్యార్థి",
};

/** The label a work type is shown with. The DATA VALUE never changes - filters and stored
 *  profiles are keyed by it - and an unknown value falls through to itself rather than to
 *  an empty option, so a value added to the API tomorrow still renders something a member
 *  can read. The Telugu page renders Telugu; that is the whole rule. */
export function workTypeLabel(value: string, te: boolean): string {
  if (!te) return value;
  if (value === "Housewife / Homemaker (గృహిణి)") return "గృహిణి";
  return WORK_TYPE_TELUGU[value] || WORK_TYPE_FILTER_EXTRA[value] || value;
}

// =========================================================================
// 💰 GRANULAR SALARY RANGES IN LAKHS & CRORES (లక్షలు & కోట్లలో వేతనం)
// =========================================================================
export interface SalaryItem {
  id: string;
  en: string;
  te: string;
  display: string;
  minLakhs: number;
}

export const SALARIES_DETAILED: SalaryItem[] = [
  { id: "1L - 2L", en: "₹1 - 2 Lakhs / year", te: "₹1 - 2 లక్షలు / సం॥", display: "₹1 - 2 Lakhs / yr (₹1 - 2 లక్షలు)", minLakhs: 1 },
  { id: "2L - 3L", en: "₹2 - 3 Lakhs / year", te: "₹2 - 3 లక్షలు / సం॥", display: "₹2 - 3 Lakhs / yr (₹2 - 3 లక్షలు)", minLakhs: 2 },
  { id: "3L - 4L", en: "₹3 - 4 Lakhs / year", te: "₹3 - 4 లక్షలు / సం॥", display: "₹3 - 4 Lakhs / yr (₹3 - 4 లక్షలు)", minLakhs: 3 },
  { id: "4L - 5L", en: "₹4 - 5 Lakhs / year", te: "₹4 - 5 లక్షలు / సం॥", display: "₹4 - 5 Lakhs / yr (₹4 - 5 లక్షలు)", minLakhs: 4 },
  { id: "5L - 6L", en: "₹5 - 6 Lakhs / year", te: "₹5 - 6 లక్షలు / సం॥", display: "₹5 - 6 Lakhs / yr (₹5 - 6 లక్షలు)", minLakhs: 5 },
  { id: "6L - 7L", en: "₹6 - 7 Lakhs / year", te: "₹6 - 7 లక్షలు / సం॥", display: "₹6 - 7 Lakhs / yr (₹6 - 7 లక్షలు)", minLakhs: 6 },
  { id: "7L - 8L", en: "₹7 - 8 Lakhs / year", te: "₹7 - 8 లక్షలు / సం॥", display: "₹7 - 8 Lakhs / yr (₹7 - 8 లక్షలు)", minLakhs: 7 },
  { id: "8L - 10L", en: "₹8 - 10 Lakhs / year", te: "₹8 - 10 లక్షలు / సం॥", display: "₹8 - 10 Lakhs / yr (₹8 - 10 లక్షలు)", minLakhs: 8 },
  { id: "10L - 12L", en: "₹10 - 12 Lakhs / year", te: "₹10 - 12 లక్షలు / సం॥", display: "₹10 - 12 Lakhs / yr (₹10 - 12 లక్షలు)", minLakhs: 10 },
  { id: "12L - 15L", en: "₹12 - 15 Lakhs / year", te: "₹12 - 15 లక్షలు / సం॥", display: "₹12 - 15 Lakhs / yr (₹12 - 15 లక్షలు)", minLakhs: 12 },
  { id: "15L - 20L", en: "₹15 - 20 Lakhs / year", te: "₹15 - 20 లక్షలు / సం॥", display: "₹15 - 20 Lakhs / yr (₹15 - 20 లక్షలు)", minLakhs: 15 },
  { id: "20L - 25L", en: "₹20 - 25 Lakhs / year", te: "₹20 - 25 లక్షలు / సం॥", display: "₹20 - 25 Lakhs / yr (₹20 - 25 లక్షలు)", minLakhs: 20 },
  { id: "25L - 30L", en: "₹25 - 30 Lakhs / year", te: "₹25 - 30 లక్షలు / సం॥", display: "₹25 - 30 Lakhs / yr (₹25 - 30 లక్షలు)", minLakhs: 25 },
  { id: "30L - 40L", en: "₹30 - 40 Lakhs / year", te: "₹30 - 40 లక్షలు / సం॥", display: "₹30 - 40 Lakhs / yr (₹30 - 40 లక్షలు)", minLakhs: 30 },
  { id: "40L - 50L", en: "₹40 - 50 Lakhs / year", te: "₹40 - 50 లక్షలు / సం॥", display: "₹40 - 50 Lakhs / yr (₹40 - 50 లక్షలు)", minLakhs: 40 },
  { id: "50L - 75L", en: "₹50 - 75 Lakhs / year", te: "₹50 - 75 లక్షలు / సం॥", display: "₹50 - 75 Lakhs / yr (₹50 - 75 లక్షలు)", minLakhs: 50 },
  { id: "75L - 1Cr", en: "₹75 Lakhs - ₹1 Crore / year", te: "₹75 లక్షలు - ₹1 కోటి / సం॥", display: "₹75 Lakhs - 1 Cr (₹75లక్షలు - 1కోటి)", minLakhs: 75 },
  { id: "1Cr - 1.5Cr", en: "₹1 Crore - ₹1.5 Crore / year", te: "₹1 - 1.5 కోట్లు / సం॥", display: "₹1 - 1.5 Cr / yr (₹1 - 1.5 కోట్లు)", minLakhs: 100 },
  { id: "1.5Cr - 2Cr", en: "₹1.5 Crore - ₹2 Crore / year", te: "₹1.5 - 2 కోట్లు / సం॥", display: "₹1.5 - 2 Cr / yr (₹1.5 - 2 కోట్లు)", minLakhs: 150 },
  { id: "2Cr+", en: "₹2 Crore+ / year", te: "₹2 కోట్లకు పైగా / సం॥", display: "₹2 Crore+ / yr (₹2 కోట్లకు పైగా)", minLakhs: 200 },
  { id: "Under 1L", en: "Under ₹1 Lakh / Not Disclosed", te: "రూ. 1 లక్ష లోపు / అప్లై అవ్వదు", display: "రూ. 1 లక్ష లోపు / వర్తించదు (Under 1L)", minLakhs: 0 },
];

export const SALARIES: string[] = SALARIES_DETAILED.map((s) => s.en);

export const SALARY_TELUGU: Record<string, string> = (() => {
  const map: Record<string, string> = {
    "Not specified": "వర్తించదు / పేర్కొనలేదు",
    "1L - 2L": "₹1 - 2 లక్షలు / సం॥",
    "2L - 4L": "₹2 - 4 లక్షలు / సం॥",
    "4L - 6L": "₹4 - 6 లక్షలు / సం॥",
    "6L - 8L": "₹6 - 8 లక్షలు / సం॥",
    "8L - 10L": "₹8 - 10 లక్షలు / సం॥",
    "10L - 15L": "₹10 - 15 లక్షలు / సం॥",
    "15L - 20L": "₹15 - 20 లక్షలు / సం॥",
    "20L - 30L": "₹20 - 30 లక్షలు / సం॥",
    "30L+": "₹30 లక్షల పైగా",
    "50L+": "₹50 లక్షల పైగా",
    "1Cr+": "₹1 కోటి పైగా",
  };
  SALARIES_DETAILED.forEach((s) => {
    map[s.en] = s.te;
    map[s.id] = s.te;
  });
  return map;
})();

// =========================================================================
// 🎓 CATEGORIZED & COMPREHENSIVE EDUCATIONS (సమగ్ర విద్యా వివరాలు)
// =========================================================================
export interface EducationCategory {
  category: string;
  categoryTe: string;
  items: { code: string; en: string; te: string; display: string }[];
}

export const EDUCATION_CATEGORIES: EducationCategory[] = [
  {
    category: "Engineering & Technology",
    categoryTe: "ఇంజనీరింగ్ & సాంకేతిక విద్య",
    items: [
      { code: "BTech", en: "B.Tech / B.E.", te: "బి.టెక్ / బి.ఇ", display: "B.Tech / B.E. (బి.టెక్)" },
      { code: "MTech", en: "M.Tech / M.E.", te: "ఎం.టెక్ / ఎం.ఇ", display: "M.Tech / M.E. (ఎం.టెక్)" },
      { code: "MS Abroad", en: "MS in USA / Abroad", te: "ఎం.ఎస్ (విదేశాల్లో చదువు)", display: "MS Abroad (ఎం.ఎస్ విదేశాలు)" },
      { code: "MCA", en: "MCA", te: "ఎం.సి.ఎ", display: "MCA (ఎం.సి.ఎ)" },
      { code: "BCA", en: "BCA / B.Sc Computer Science", te: "బి.సి.ఎ / కంప్యూటర్స్", display: "BCA / Computers (బి.సి.ఎ)" },
      { code: "Diploma", en: "Polytechnic / Diploma", te: "పాలిటెక్నిక్ / డిప్లొమా", display: "Polytechnic / Diploma (డిప్లొమా)" },
    ],
  },
  {
    category: "Medicine & Healthcare",
    categoryTe: "వైద్య & హెల్త్‌కేర్ విద్య",
    items: [
      { code: "MBBS", en: "MBBS", te: "ఎం.బి.బి.ఎస్ (డాక్టర్)", display: "MBBS (డాక్టర్)" },
      { code: "MD/MS", en: "MD / MS (Medical Specialist)", te: "ఎం.డి / ఎం.ఎస్ (స్పెషలిస్ట్)", display: "MD / MS Specialist (స్పెషలిస్ట్ డాక్టర్)" },
      { code: "DM/MCh", en: "DM / M.Ch (Super Specialist)", te: "సూపర్ స్పెషలిస్ట్ డాక్టర్", display: "DM / M.Ch Super Specialist" },
      { code: "BDS", en: "BDS (Dental)", te: "బి.డి.ఎస్ (దంత వైద్యం)", display: "BDS (దంత వైద్యం)" },
      { code: "MDS", en: "MDS (Dental Specialist)", te: "ఎం.డి.ఎస్ (డెంటల్ స్పెషలిస్ట్)", display: "MDS (డెంటల్ స్పెషలిస్ట్)" },
      { code: "BPharm", en: "B.Pharm / M.Pharm / Pharm.D", te: "ఫార్మసీ / ఫార్మ్ డి", display: "B.Pharm / Pharm.D (ఫార్మసీ)" },
      { code: "Nursing", en: "B.Sc Nursing / Allied Health", te: "నర్సింగ్ / హెల్త్‌కేర్", display: "B.Sc Nursing (నర్సింగ్)" },
      { code: "Physio", en: "BPT / MPT (Physiotherapy)", te: "ఫిజియోథెరపీ", display: "BPT / MPT Physiotherapy" },
      { code: "Ayush", en: "BAMS / BHMS (Ayurveda/Homeo)", te: "ఆయుర్వేద / హోమియోపతి", display: "BAMS / BHMS (ఆయుర్వేద/హోమియో)" },
    ],
  },
  {
    category: "Management, Finance & Commerce",
    categoryTe: "మేనేజ్‌మెంట్ & కామర్స్ / ఫైనాన్స్",
    items: [
      { code: "MBA", en: "MBA / PGDM", te: "ఎం.బి.ఎ / పి.జి.డి.ఎం", display: "MBA / PGDM (మేనేజ్‌మెంట్)" },
      { code: "CA", en: "CA (Chartered Accountant)", te: "సి.ఎ (చార్టర్డ్ అకౌంటెంట్)", display: "CA (చార్టర్డ్ అకౌంటెంట్)" },
      { code: "CMA/ICWA", en: "CMA / ICWA", te: "సి.ఎం.ఎ / ఐ.సి.డబ్ల్యు.ఎ", display: "CMA / ICWA (కాస్ట్ అకౌంటెంట్)" },
      { code: "CS", en: "CS (Company Secretary)", te: "కంపెనీ సెక్రటరీ (CS)", display: "CS (కంపెనీ సెక్రటరీ)" },
      { code: "CFA/CPA", en: "CFA / CPA / US CMA", te: "సి.ఎఫ్.ఎ / సి.పి.ఎ", display: "CFA / CPA (గ్లోబల్ ఫైనాన్స్)" },
      { code: "BCom", en: "B.Com / B.Com (Computers)", te: "బి.కాం / కంప్యూటర్స్", display: "B.Com (బి.కాం)" },
      { code: "MCom", en: "M.Com", te: "ఎం.కాం", display: "M.Com (ఎం.కాం)" },
      { code: "BBA", en: "BBA / BBM", te: "బి.బి.ఎ / బి.బి.ఎం", display: "BBA / BBM" },
    ],
  },
  {
    category: "Law, Civil Services & Professional",
    categoryTe: "న్యాయ & వృత్తి విద్యా కోర్సులు",
    items: [
      { code: "LLB", en: "LLB / BL (Law)", te: "ఎల్.ఎల్.బి / న్యాయవాది", display: "LLB / Law (న్యాయవాది)" },
      { code: "LLM", en: "LLM (Master of Law)", te: "ఎల్.ఎల్.ఎం (మాస్టర్స్ ఇన్ లా)", display: "LLM (మాస్టర్స్ ఇన్ లా)" },
      { code: "CivilServices", en: "IAS / IPS / IFS / Group-1", te: "సివిల్ సర్వీసెస్ / గ్రూప్-1", display: "Civil Services / Group 1 (సివిల్స్)" },
      { code: "BArch", en: "B.Arch / M.Arch (Architecture)", te: "ఆర్కిటెక్చర్", display: "B.Arch / Architecture" },
      { code: "Design", en: "Design / Fashion (NIFT / NID)", te: "ఫ్యాషన్ & డిజైనింగ్", display: "NIFT / NID Fashion Design" },
      { code: "Aviation", en: "Pilot / Aviation / Hotel Mgmt", te: "పైలట్ / హోటల్ మేనేజ్మెంట్", display: "Pilot / Aviation / Hotel Mgmt" },
    ],
  },
  {
    category: "Science, Arts, Teaching & Ph.D",
    categoryTe: "సైన్స్, ఆర్ట్స్, టీచింగ్ & పరిశోధన",
    items: [
      { code: "PhD", en: "Ph.D / Doctorate", te: "పిహెచ్.డి (డాక్టరేట్)", display: "Ph.D / Doctorate (డాక్టరేట్)" },
      { code: "PostDoc", en: "Post Doctorate", te: "పోస్ట్ డాక్టరేట్ (పరిశోధన)", display: "Post Doctorate (పరిశోధన)" },
      { code: "BSc", en: "B.Sc (Sciences)", te: "బి.ఎస్సీ", display: "B.Sc (బి.ఎస్సీ)" },
      { code: "MSc", en: "M.Sc (Sciences)", te: "ఎం.ఎస్సీ", display: "M.Sc (ఎం.ఎస్సీ)" },
      { code: "BA", en: "B.A (Arts / Humanities)", te: "బి.ఎ", display: "B.A (బి.ఎ)" },
      { code: "MA", en: "M.A (Master of Arts)", te: "ఎం.ఎ", display: "M.A (ఎం.ఎ)" },
      { code: "BEd", en: "B.Ed / M.Ed", te: "బి.ఇడి / ఎం.ఇడి (టీచర్ విద్య)", display: "B.Ed / M.Ed (ఉపాధ్యాయ విద్య)" },
    ],
  },
  {
    category: "Schooling & Intermediate",
    categoryTe: "పాఠశాల & ఇంటర్మీడియట్",
    items: [
      { code: "Intermediate", en: "Intermediate / 10+2", te: "ఇంటర్మీడియట్ (10+2)", display: "Intermediate / +2 (ఇంటర్)" },
      { code: "SSC", en: "10th / SSC", te: "10వ తరగతి (ఎస్.ఎస్.సి)", display: "10th / SSC (10వ తరగతి)" },
      { code: "Other", en: "Other Education", te: "ఇతర విద్యాభ్యాసం", display: "Other Education (ఇతర విద్య)" },
    ],
  },
];

export const EDUCATIONS: string[] = EDUCATION_CATEGORIES.flatMap((c) => c.items.map((i) => i.en));

export const EDUCATION_TELUGU: Record<string, string> = (() => {
  const map: Record<string, string> = {
    "BTech": "బి.టెక్ / బి.ఇ",
    "BE": "బి.ఇ",
    "MTech": "ఎం.టెక్",
    "MBBS": "డాక్టర్ (MBBS)",
    "BCom": "బి.కాం",
    "BSc": "బి.ఎస్సీ",
    "BA": "బి.ఎ",
    "BBA": "బి.బి.ఎ",
    "BEd": "బి.ఇడి",
    "BPharm": "ఫార్మసీ",
    "BDS": "డెంటల్ (BDS)",
    "LLB": "న్యాయవాది (LLB)",
    "MCom": "ఎం.కాం",
    "MSc": "ఎం.ఎస్సీ",
    "MA": "ఎం.ఎ",
    "MBA": "ఎం.బి.ఎ",
    "MCA": "ఎం.సి.ఎ",
    "MD": "స్పెషలిస్ట్ డాక్టర్ (MD)",
    "MS": "స్పెషలిస్ట్ డాక్టర్ (MS)",
    "MPharm": "ఎం.ఫార్మసీ",
    "PhD": "డాక్టరేట్ (PhD)",
    "CA": "చార్టర్డ్ అకౌంటెంట్ (CA)",
    "ICWA": "ఐ.సి.డబ్ల్యు.ఎ",
    "Diploma": "డిప్లొమా / పాలిటెక్నిక్",
    "Intermediate": "ఇంటర్మీడియట్",
    "SSC": "10వ తరగతి",
    "Other": "ఇతర విద్యార్హత",
  };
  EDUCATION_CATEGORIES.forEach((cat) => {
    cat.items.forEach((item) => {
      map[item.en] = item.te;
      map[item.code] = item.te;
    });
  });
  return map;
})();

// =========================================================================
// 💼 JOBS & OCCUPATIONS
// =========================================================================
export const JOBS = [
  "Software Engineer", "Software Architect / Lead", "Data Scientist / AI Engineer", "Engineering Manager",
  "Doctor / Physician", "Surgeon / Medical Specialist", "Dentist", "Pharmacist", "Staff Nurse / Healthcare",
  "Govt Employee (Central / State)", "IAS / IPS / Group 1 Officer", "Bank Officer / PO / Manager",
  "Teacher / School Faculty", "Lecturer / Assistant Professor", "Professor / Dean",
  "Chartered Accountant (CA)", "Financial Analyst / Auditor", "Business Owner / Entrepreneur",
  "Civil Engineer / Builder", "Mechanical / Electrical Engineer", "Lawyer / Legal Advisor",
  "Police Officer / Defence / Army", "Architect / Interior Designer", "Graphic / UI/UX Designer",
  "HR / Marketing / Sales Manager", "Customer Support / Operations", "Farmer / Farm Owner",
  "Driver / Logistics", "Self Employed / Freelancer", "Housewife / Homemaker", "Not Working / Student", "Other Occupation"
];

export const BRIDE_PREFERRED_JOBS = [
  "Housewife / Homemaker",
  "Not Working / Looking for Job",
  "Software / IT Professional",
  "Govt Employee / PSU / Bank",
  "Doctor / Medical / Healthcare",
  "Teacher / Lecturer / Professor",
  "Banking / Financial Analyst",
  "HR / Admin / Corporate",
  "Business / Entrepreneur",
  "NRI / Working Abroad",
  "Student / Higher Studies",
  "Any (Working or Homemaker)",
];

export const GROOM_PREFERRED_JOBS = [
  "Software / IT Professional",
  "Govt Employee / PSU (Central / State)",
  "Doctor / Surgeon / Medical Specialist",
  "IAS / IPS / Civil Services / Group 1",
  "Bank Officer / PO / Manager",
  "Chartered Accountant (CA) / Finance",
  "Business Owner / Industrialist / Builder",
  "Core Engineer (Civil / Mech / Electrical)",
  "Professor / Lecturer / Scientist",
  "Lawyer / Legal Professional",
  "Defence / Police / Army Officer",
  "NRI / Working Abroad (USA / UK / Canada / Gulf)",
  "Any Working Professional",
];

// =========================================================================
// 💍 CURATED COMMUNITY & SUB-COMMUNITY OPTIONS (స్వీయ వివరణకు మద్దతుతో)
// =========================================================================
export interface CasteInfo {
  en: string;
  te: string;
  display: string;
  subcastes: string[];
  /** One line on what the community is, where a sourced description exists. */
  gloss?: string;
  glossTe?: string;
}

export const CASTES_DETAILED: CasteInfo[] = [
  {
    en: "Reddy", te: "రెడ్డి", display: "రెడ్డి (Reddy)",
    subcastes: ["Pakanati Reddy", "Motati Reddy", "Gudati Reddy", "Deshathi Reddy", "Pedakanti Reddy", "Ganjam Reddy", "Renati Reddy", "Neravati Reddy", "Chitteti Reddy", "Velnati Reddy", "Pokanati Reddy", "Konda Reddy", "Ayodhyanagar Reddy", "Reddy (Any)"]
  },
  {
    en: "Kamma", te: "కమ్మ", display: "కమ్మ (Kamma)",
    subcastes: ["Chowdary", "Choudary", "Pedda Kamma", "Chinna Kamma", "Godachati Kamma", "Gampa Kamma", "Illuvellani Kamma", "Kamma (Any)"]
  },
  {
    en: "Kapu", te: "కాపు", display: "కాపు (Kapu)",
    subcastes: ["Ontari", "Turupu Kapu", "Palli Kapu", "Kapu (Telangana)", "Kapu (Coastal AP)", "Kapu (Rayalaseema)", "Kapu (Any)"]
  },
  {
    en: "Arya Vysya", te: "ఆర్య వైశ్య", display: "ఆర్య వైశ్య (Arya Vysya)",
    subcastes: ["Arya Vysya", "Komati", "Kanyaka Parameswari", "Beri Vysya", "Trivarnika Vysya", "Kalinga Vysya", "Sadhu Chetty", "Vysya (Any)"]
  },
  {
    en: "Brahmin", te: "బ్రాహ్మణ", display: "బ్రాహ్మణ (Brahmin)",
    subcastes: ["Vaidiki Brahmin (Velanadu)", "Vaidiki Brahmin (Venginadu)", "Vaidiki Brahmin (Mulakanadu)", "Vaidiki Brahmin (Telaganya)", "Vaidiki Brahmin (Kasalanadu)", "Niyogi Brahmin (Aruvela)", "Niyogi Brahmin (Nandavarika)", "Niyogi Brahmin (Prathamasaki)", "Golconda Vyapari", "Sistla", "Dravida Brahmin", "Smartha", "Madhwa", "Sri Vaishnava (Iyengar)", "Iyer", "Karnakammalu", "Brahmin (Any)"]
  },
  {
    en: "Padmashali", te: "పద్మశాలి", display: "పద్మశాలి (Padmashali)",
    subcastes: ["Padmasali", "Sali", "Pattusali", "Thogata", "Senapathula", "Karna Bhakthulu", "Swakula Sali", "Padmashali (Any)"]
  },
  {
    en: "Yadava", te: "యాదవ", display: "యాదవ (Yadava / Golla)",
    subcastes: ["Golla", "Kuruma", "Yerra Golla", "Puja Golla", "Karna Golla", "Ala Golla", "Gopala", "Yadava (Any)"]
  },
  {
    en: "Goud", te: "గౌడ్", display: "గౌడ్ (Goud / Ediga)",
    subcastes: ["Ediga", "Gamalla", "Idiga", "Gouda", "Settibalija Goud", "Kavali", "Kalalee", "Goud (Any)"]
  },
  {
    en: "Mudiraj", te: "ముదిరాజ్", display: "ముదిరాజ్ (Mudiraj)",
    subcastes: ["Mudiraju", "Mutrasi", "Tenugollu", "Bant", "Palegarlu", "Mudiraj (Any)"]
  },
  {
    en: "Velama", te: "వెలమ", display: "వెలమ (Velama)",
    subcastes: ["Padma Velama", "Adi Velama", "Koppula Velama", "Velama Dora", "Velama (Any)"]
  },
  {
    en: "Munnuru Kapu", te: "మున్నూరు కాపు", display: "మున్నూరు కాపు (Munnuru Kapu)",
    subcastes: ["Munnuru", "Munnurukapu Patel", "Munnuru Kapu (Any)"]
  },
  {
    en: "Balija", te: "బలిజ", display: "బలిజ (Balija)",
    subcastes: ["Gajula Balija", "Setti Balija", "Surya Balija", "Sadhu Balija", "Lingadhari Balija", "Raju Balija", "Balija (Any)"]
  },
  {
    en: "Telaga", te: "తెలగ", display: "తెలగ (Telaga)",
    subcastes: ["Telaga", "Kamma Telaga", "Penta Telaga", "Telaga (Any)"]
  },
  {
    en: "Viswabrahmin", te: "విశ్వబ్రాహ్మణ", display: "విశ్వబ్రాహ్మణ (Viswabrahmin / Viswakarma)",
    subcastes: ["Kamsali (Gold)", "Kammari (Blacksmith)", "Kanchari (Bronze)", "Vadla / Vadrangi (Carpenter)", "Ausula / Silpi (Sculptor)", "Viswabrahmana", "Achari", "Viswakarma (Any)"]
  },
  {
    en: "Raju", te: "రాజు", display: "రాజు (Raju / Kshatriya)",
    subcastes: ["Kshatriya", "Rajulu", "Surya Vamsam", "Chandra Vamsam", "Vanniyar Raju", "Raju (Any)"]
  },
  {
    en: "Koppula Velama", te: "కొప్పుల వెలమ", display: "కొప్పుల వెలమ (Koppula Velama)",
    subcastes: ["Koppula Velama", "Velama (Any)"]
  },
  {
    en: "Kalinga", te: "కాళింగ", display: "కాళింగ (Kalinga)",
    subcastes: ["Buragam Kalinga", "Pandava Kalinga", "Kalinga (Any)"]
  },
  {
    en: "Boya", te: "బోయ", display: "బోయ (Boya / Valmiki)",
    subcastes: ["Valmiki", "Boya", "Nayak", "Talari", "Boya (Any)"]
  },
  {
    en: "Kuruba", te: "కురుబ", display: "కురుబ (Kuruba / Kuruva)",
    subcastes: ["Kuruva", "Gorrela Kuruba", "Hattikankana", "Unnikankana", "Kuruba (Any)"]
  },
  {
    en: "Vaddera", te: "వడ్డెర", display: "వడ్డెర (Vaddera)",
    subcastes: ["Odde", "Bandi Vaddera", "Rathi Vaddera", "Uppu Vaddera", "Vaddera (Any)"]
  },
  {
    en: "Rajaka", te: "రజక", display: "రజక (Rajaka / Chakali)",
    subcastes: ["Chakali", "Dhobi", "Madivala", "Rajaka (Any)"]
  },
  {
    en: "Nayee Brahmin", te: "నాయీ బ్రాహ్మణ", display: "నాయీ బ్రాహ్మణ (Nayee Brahmin / Mangali)",
    subcastes: ["Mangali", "Nayi-Brahmin", "Dhanujaya", "Nayee Brahmin (Any)"]
  },
  {
    en: "Kummara", te: "కుమ్మరి", display: "కుమ్మరి (Kummara / Salivahana)",
    subcastes: ["Kulala", "Salivahana", "Kumbhar", "Kummara (Any)"]
  },
  {
    en: "Devanga", te: "దేవాంగ", display: "దేవాంగ (Devanga)",
    subcastes: ["Devanga Chettiar", "Hatagar", "Devanga (Any)"]
  },
  {
    en: "Gandla", te: "గాండ్ల", display: "గాండ్ల (Gandla / Telikula)",
    subcastes: ["Telikula", "Vaniyan", "Gandla (Any)"]
  },
  {
    en: "Uppara", te: "ఉప్పర", display: "ఉప్పర (Uppara / Sagara)",
    subcastes: ["Sagara", "Chetti Uppara", "Uppara (Any)"]
  },
  {
    en: "Srisayana", te: "శ్రీశయన", display: "శ్రీశయన (Srisayana / Segidi)",
    subcastes: ["Segidi", "Srisayana (Any)"]
  },
  {
    en: "Bestha", te: "బెస్త", display: "బెస్త (Bestha / Gangaputra)",
    subcastes: ["Gangaputra", "Kabbili", "Gundla", "Jalari", "Bestha (Any)"]
  },
  {
    en: "Gavara", te: "గవర", display: "గవర (Gavara)",
    subcastes: ["Gavara", "Gavara Komati", "Gavara (Any)"]
  },
  {
    en: "Bhatraju", te: "భట్రాజు", display: "భట్రాజు (Bhatraju)",
    subcastes: ["Bhatraju", "Raju (Any)"]
  },
  {
    en: "Perika", te: "పెరిక", display: "పెరిక (Perika / Puragiri Kshatriya)",
    subcastes: ["Puragiri Kshatriya", "Perika (Any)"]
  },
  {
    en: "Togata", te: "తొగట", display: "తొగట (Togata / Togataveera)",
    subcastes: ["Togataveera", "Togata Kshatriya", "Togata (Any)"]
  },
  {
    en: "Jangam", te: "జంగం", display: "జంగం (Jangam)",
    subcastes: ["Veerasaiva Jangam", "Silavanth", "Jangam (Any)"]
  },
  {
    en: "Lingayat", te: "లింగాయత", display: "లింగాయత (Lingayat / Veerasaiva)",
    subcastes: ["Veerasaiva Lingayat", "Panchamasali", "Banajiga", "Sadar", "Lingayat (Any)"]
  },
  {
    en: "Are Katika", te: "ఆరెకటిక", display: "ఆరెకటిక (Are Katika / Katika)",
    subcastes: ["Suryavamsi Katika", "Are Katika", "Katika (Any)"]
  },
  {
    en: "Meru", te: "మేరు", display: "మేరు (Meru / Darji / Tailor)",
    subcastes: ["Meru Darji", "Shimpi", "Namdev Darji", "Meru (Any)"]
  },
  {
    en: "Medari", te: "మేదరి", display: "మేదరి (Medari / Mahendra)",
    subcastes: ["Medari", "Mahendra", "Medara (Any)"]
  },
  {
    en: "Bondili", te: "బొందిలి", display: "బొందిలి (Bondili / Rajput)",
    subcastes: ["Bondili Rajput", "Bondili (Any)"]
  },
  {
    en: "Mala", te: "మాల", display: "మాల (Mala)",
    subcastes: ["Mala Ayawaru", "Mala Dasari", "Mala Jangam", "Reddi Mala", "Sarindla", "Mala (Any)"]
  },
  {
    en: "Madiga", te: "మాదిగ", display: "మాదిగ (Madiga)",
    subcastes: ["Madiga Dasu", "Mashteen", "Madiga Dasari", "Bavuri", "Sindhollu", "Madiga (Any)"]
  },
  {
    en: "Adi Andhra", te: "ఆది ఆంధ్ర", display: "ఆది ఆంధ్ర (Adi Andhra / Adi Dravida)",
    subcastes: ["Adi Dravida", "Arundhatiya", "Relli", "Arwa Mala", "Adi Andhra (Any)"]
  },
  {
    en: "Lambada", te: "లంబాడి", display: "లంబాడి (Lambada / Banjara)",
    subcastes: ["Banjara", "Lambadi", "Lambani", "Sugali", "Gor", "Lambada (Any)"]
  },
  {
    en: "Koya", te: "కోయ", display: "కోయ (Koya)",
    subcastes: ["Koitur", "Gutti Koya", "Raja Koya", "Koya (Any)"]
  },
  {
    en: "Gond", te: "గోండ", display: "గోండ (Gond / Rajgond)",
    subcastes: ["Rajgond", "Naikpod", "Muria", "Gond (Any)"]
  },
  {
    en: "SC Others", te: "ఇతర SC సమాజాలు", display: "ఇతర SC సమాజాలు (SC Others)",
    subcastes: ["Samban", "Dandasi", "Bindla", "Chamar", "Bhovi", "Thoti", "SC Others (Any)"]
  },
  {
    en: "ST Others", te: "ఇతర ST తెగలు", display: "ఇతర ST తెగలు (ST Others)",
    subcastes: ["Chenchu", "Bagata", "Konda Reddi", "Savara", "Andh", "Yanadi", "Yerukula", "Kolam", "Pardhan", "Konda Dora", "ST Others (Any)"]
  },
  // ── Communities that were selectable at registration but missing from the
  // ── catalogue (so they never appeared in search filters).
  {
    en: "Dasari", te: "దాసరి", display: "దాసరి (Dasari)",
    subcastes: ["Dasari", "Dasari (Any)"]
  },
  {
    en: "Jalari", te: "జాలరి", display: "జాలరి (Jalari)",
    subcastes: ["Jalari", "Neyyala", "Vadde Jalari", "Jalari (Any)"]
  },
  {
    en: "Jogi", te: "జోగి", display: "జోగి (Jogi)",
    subcastes: ["Jogi", "Jogini", "Jogi (Any)"]
  },
  {
    en: "Vadabalija", te: "వాడబలిజ", display: "వాడబలిజ (Vadabalija)",
    subcastes: ["Vadabalija", "Agnikula Kshatriya", "Palli", "Vadabalija (Any)"]
  },
  // ── Communities commonly searched in Telangana / Andhra Pradesh that had no
  // ── entry at all.
  {
    en: "Marwari", te: "మార్వాడీ", display: "మార్వాడీ (Marwari)",
    subcastes: ["Agarwal", "Bania", "Gupta", "Jaiswal", "Khandelwal", "Maheshwari", "Oswal", "Porwal", "Marwari (Any)"]
  },
  {
    en: "Gujarati", te: "గుజరాతీ", display: "గుజరాతీ (Gujarati)",
    subcastes: ["Patel", "Shah", "Modh", "Kutchhi", "Vaishnav", "Gujarati (Any)"]
  },
  {
    en: "Punjabi", te: "పంజాబీ", display: "పంజాబీ (Punjabi)",
    subcastes: ["Arora", "Khatri", "Bhatia", "Saini", "Punjabi (Any)"]
  },
  {
    en: "Marathi", te: "మరాఠీ", display: "మరాఠీ (Marathi)",
    subcastes: ["Maratha", "Kunbi", "Deshastha Brahmin", "Kokanastha Brahmin", "Marathi (Any)"]
  },
  {
    en: "Vokkaliga", te: "వొక్కలిగ", display: "వొక్కలిగ (Vokkaliga)",
    subcastes: ["Gowda", "Reddy Vokkaliga", "Vokkaliga (Any)"]
  },
  {
    en: "Nair", te: "నాయర్", display: "నాయర్ (Nair)",
    subcastes: ["Nair", "Menon", "Nambiar", "Panicker", "Nair (Any)"]
  },
  {
    en: "Nadar", te: "నాదార్", display: "నాదార్ (Nadar)",
    subcastes: ["Nadar", "Hindu Nadar", "Nadar (Any)"]
  },
  {
    en: "Odia", te: "ఒడియా", display: "ఒడియా (Odia)",
    subcastes: ["Khandayat", "Odia Brahmin", "Karan", "Odia (Any)"]
  },
  {
    en: "Bengali", te: "బెంగాలీ", display: "బెంగాలీ (Bengali)",
    subcastes: ["Bengali Brahmin", "Kayastha", "Baidya", "Bengali (Any)"]
  },
  {
    en: "Intercaste", te: "కుల పట్టింపు లేదు", display: "కుల పట్టింపు లేదు (Caste No Bar / Intercaste)",
    subcastes: ["Caste No Bar", "Intercaste", "Any"]
  },
  {
    en: OTHER_COMMUNITY_OPTION, te: "ఇతర / స్వయంగా పేర్కొన్న సమాజం",
    display: "ఇతర / స్వయంగా పేర్కొన్న సమాజం (ఇతర / మీరే రాసుకున్నది)",
    subcastes: []
  },
].map((community) => ({
  ...community,
  subcastes: sortUniqueOptions(community.subcastes),
})).sort((a, b) => a.en.localeCompare(b.en, "en", { sensitivity: "base" }));

// =========================================================================
// 🕌 TELUGU MUSLIM COMMUNITIES (ముస్లిం సమాజాలు)
// =========================================================================
// Sourced 2026-12-16 from the Telangana/AP Muslim BC-E schedule (Act 26 of 2007,
// indiacode.nic.in) and from the community names Telugu Muslim families list on
// Telugu matrimony profiles (telugumatrimony.com/muslim-matrimony,
// telugushaadi.com). Names a family would say out loud, not a religious studies
// taxonomy: the previous list carried Ansari, Bohra, Khoja, Memons and Mapila,
// which Telugu families do not use.
// Held back, not forgotten: Mehtar (real, but naming a stigmatised community in a
// public directory is the owner's decision) and "Jamat" (could not be sourced as a
// community label). See backend/community_catalog.json → held_back.
export const MUSLIM_COMMUNITIES_DETAILED: CasteInfo[] = [
  { en: "Caste No Bar", te: "కుల పట్టింపు లేదు", display: "కుల పట్టింపు లేదు (Caste No Bar)", subcastes: [] },
  { en: "Chaush", te: "చౌష్", display: "చౌష్ (Chaush)", subcastes: [] , gloss: "Hadhrami-Yemeni families, concentrated around Barkas in Hyderabad.", glossTe: "హైదరాబాద్ బార్కాస్ ప్రాంతంలో ఉండే హద్రమౌత్ (యెమెన్) వంశీయుల కుటుంబాలు." },
  {
    en: "Dudekula", te: "దూదేకుల", display: "దూదేకుల (Dudekula)",
    subcastes: ["Dudekula (Any)", "Laddaf", "Pinjari"],
    gloss: "Telugu-speaking cotton carders; also called Noorbasha, Laddaf or Pinjari.",
    glossTe: "తెలుగు మాట్లాడే పత్తి దూదేకుల వర్గం; నూర్‌బాషా, లద్దాఫ్, పింజారి అని కూడా అంటారు."
  },
  { en: "Labbai", te: "లబ్బాయి", display: "లబ్బాయి (Labbai)", subcastes: ["Labbai (Any)"] , gloss: "Tamil-origin Muslim trading families settled in Andhra and Telangana.", glossTe: "ఆంధ్ర, తెలంగాణలో స్థిరపడిన తమిళ మూలాల వర్తక కుటుంబాలు." },
  { en: "Mughal", te: "మొఘల్", display: "మొఘల్ (Mughal)", subcastes: ["Mughal (Any)"] , gloss: "Families who claim Mughal descent.", glossTe: "మొఘల్ వంశానికి చెందినమని చెప్పుకునే కుటుంబాలు." },
  { en: "Other Muslim", te: "ఇతర ముస్లిం", display: "ఇతర ముస్లిం (Other Muslim)", subcastes: [] },
  { en: "Pathan", te: "పఠాన్", display: "పఠాన్ (Pathan)", subcastes: ["Pathan (Any)"] , gloss: "Families who claim Pashtun descent; also called Khan.", glossTe: "పఠాన్ (పష్తూన్) వంశీయుల కుటుంబాలు; ఖాన్ అని కూడా అంటారు." },
  { en: "Qureshi", te: "ఖురేషి", display: "ఖురేషి (Qureshi)", subcastes: ["Qureshi (Any)", "Khasab"] , gloss: "Butcher families; also called Khasab.", glossTe: "కసాయి వృత్తి కుటుంబాలు; ఖసబ్ అని కూడా అంటారు." },
  { en: "Sheikh", te: "షేక్", display: "షేక్ (Sheikh)", subcastes: ["Sheikh (Any)"] , gloss: "The broadest Muslim community label in Telangana, used by many local convert and trader families.", glossTe: "తెలంగాణలో అత్యధిక మంది ఉపయోగించే ముస్లిం సమాజ పేరు." },
  { en: "Siddi", te: "సిద్ధి", display: "సిద్ధి (Siddi)", subcastes: ["Siddi (Any)", "Yaba", "Habshi"] , gloss: "African-descent families; also called Habshi or Yaba.", glossTe: "ఆఫ్రికా మూలాల కుటుంబాలు; హబ్షి, యాబ అని కూడా అంటారు." },
  { en: "Syed", te: "సయ్యద్", display: "సయ్యద్ (Syed)", subcastes: ["Syed (Any)"] , gloss: "Families who claim descent from the Prophet; the strictest marriage line among Telugu Muslims.", glossTe: "ప్రవక్త వంశీయులమని చెప్పుకునే కుటుంబాలు; వివాహంలో కఠినమైన సరిహద్దు." },
].map((community) => ({
  ...community,
  subcastes: sortUniqueOptions(community.subcastes),
})).sort((a, b) => a.en.localeCompare(b.en, "en", { sensitivity: "base" }));

// =========================================================================
// ✝️ TELUGU CHRISTIAN COMMUNITIES (క్రైస్తవ సమాజాలు)
// =========================================================================
// Caste background is the community, and the denomination is a separate question
// answered by CHRISTIAN_DENOMINATIONS. Flattening the two into one list would ask
// a member to choose between a community and a church, so they stay apart.
//
// KAMMA IS NOT OFFERED HERE, AND THE OTHER FOUR ARE. Converted Christian, Mala,
// Madiga and Reddy are each attested as a label Telugu Christian families state:
// Kiranmai Marriage Links names Converted Christian in its own Andhra/Telangana
// title, Mala and Madiga are reported as Dalit Christian backgrounds (Indian
// Express; Moche on Dalit Christians in South India), and Matchfinder carries
// member profiles titled "Christian Reddy / Reddy Christian" from Kurnool,
// Hyderabad and Kadapa - a member stating it rather than a service asserting it.
// Kamma has no such evidence: the only Kamma profiles on that site are on the
// general side, which means Hindu Kamma, and the single claim that pastors are
// Kamma converts describes pastors rather than a label a family states. A
// directory that says who a community contains is a public statement about that
// community, so Kamma waits for a source.
//
// The field stays required: seven options remain, four of them named backgrounds
// (Converted Christian, Madiga, Mala, Reddy) and three generic (no preference,
// other Christian, the member's own words), so withdrawing one narrows the list
// without locking anyone out. The backend keeps
// Kamma accepted for a profile that already holds it (CHRISTIAN_LEGACY_GROUPS),
// and CASTE_TELUGU below still carries its Telugu spelling so a stored value
// renders. The store held no Christian profile at all on 24 December 2026, 22:15;
// re-count at merge time rather than trusting this note.
export const CHRISTIAN_COMMUNITIES_DETAILED: CasteInfo[] = [
  { en: "Caste No Bar", te: "కుల పట్టింపు లేదు", display: "కుల పట్టింపు లేదు (Caste No Bar)", subcastes: [] },
  { en: "Converted Christian", te: "మతం మారిన క్రైస్తవులు", display: "మతం మారిన క్రైస్తవులు (Converted Christian)", subcastes: [] , gloss: "Families who do not claim a caste background.", glossTe: "కుల నేపథ్యం చెప్పుకోని క్రైస్తవ కుటుంబాలు." },
  { en: "Madiga", te: "మాదిగ", display: "మాదిగ (Madiga)", subcastes: [] , gloss: "Dalit community; Christian Madigas are BC-C, not SC.", glossTe: "దళిత సమాజం; క్రైస్తవ మాదిగలు BC-C, SC కాదు." },
  { en: "Mala", te: "మాల", display: "మాల (Mala)", subcastes: [] , gloss: "Dalit community; most Telugu Protestant converts came from here, and Christian Malas are BC-C.", glossTe: "దళిత సమాజం; తెలుగు ప్రొటెస్టంట్ మతమార్పిడిలో ఎక్కువ మంది ఇక్కడి నుంచే; క్రైస్తవ మాలలు BC-C." },
  { en: "Other Christian", te: "ఇతర క్రైస్తవ", display: "ఇతర క్రైస్తవ (Other Christian)", subcastes: [] },
  { en: "Reddy", te: "రెడ్డి", display: "రెడ్డి (Reddy)", subcastes: [] , gloss: "Reddy families who converted, in Guntur and Rayalaseema.", glossTe: "మతం మారిన రెడ్డి కుటుంబాలు; గుంటూరు, రాయలసీమ ప్రాంతాల్లో." },
].map((community) => ({
  ...community,
  subcastes: sortUniqueOptions(community.subcastes),
})).sort((a, b) => a.en.localeCompare(b.en, "en", { sensitivity: "base" }));
/** Denominations Telugu Christian families name as their own. */
/* What the denomination field prints in Telugu, per value the register offers.
 *
 * Sourced 25 December 2026 from published Telugu usage, not from a speaker: Telugu
 * Wikipedia (తెలుగు క్రైస్తవులు and the denomination articles), Telugu press (ABP Desam,
 * TV9 Telugu, Andhra Jyothy, Praja Vani, Namitha News) and the church bodies' own Telugu
 * names. The rule for each is the one this file already uses: the everyday form a Telugu
 * Christian reads, never a transliteration of the English spelling.
 *
 * Four of the twelve are not plain names and say so in DENOMINATION_NOTES:
 * - Born Again stays in Latin on usage, not on kind: Telugu Christians say it in English,
 *   so the Latin form is the spoken form. It is not an English word left untranslated -
 *   docs/telugu-vocabulary.json, the decided rule, writes a common English term in Telugu
 *   script, and applied here that would print "బార్న్ ఎగైన్", which nobody says.
 * - Brethren is provisional: బ్రదరన్ is what the movement's own Telugu pages print and
 *   nothing else does, so it is marked rather than settled.
 * - Seventh-day Adventist takes the fuller form, with the spaces around Wikipedia's
 *   hyphen closed up (spacing only, not a join). The newspaper variant is recorded.
 * - Other denomination is a catch-all, not a denomination, and reads as one in Telugu.
 */
export const DENOMINATION_TELUGU: Record<string, string> = {
  "Baptist": "బాప్టిస్ట్",
  "Born Again": "Born Again",
  "Brethren": "బ్రదరన్",
  "Church of God": "చర్చ్ ఆఫ్ గాడ్",
  "CSI": "సీఎస్ఐ",
  "Lutheran (AELC)": "ఆంధ్ర ఎవాంజెలికల్ లూథరన్ చర్చి",
  "Methodist": "మెథడిస్ట్",
  "Other denomination": "ఇతర చర్చి",
  "Pentecostal": "పెంటెకోస్టల్",
  "Roman Catholic": "రోమన్ కాథలిక్",
  "Salvation Army": "సాల్వేషన్ ఆర్మీ",
  "Seventh-day Adventist": "సెవెన్త్ డే అడ్వెంటిస్ట్ చర్చి",
};

/* The note beside a name, never inside it. Same rule as CASTE_NAMES.provisional_notes:
   an annotation inside a Telugu value is one spread away from rendering to a member. */
export const DENOMINATION_NOTES: Record<string, string> = {
  "Born Again": "Telugu Christians say it in English, so the Latin form is the spoken form; the vocabulary rule would otherwise write it బార్న్ ఎగైన్",
  "Brethren": "provisional: only the movement's own Telugu pages print బ్రదరన్; no encyclopedia or newspaper does",
  "Seventh-day Adventist": "Telugu Wikipedia prints సెవెన్త్ - డే అడ్వెంటిస్ట్ చర్చి; the spaces around the hyphen are closed up here. Praja Vani, 7 Dec 2026, prints the shorter సెవెంత్ డే చర్చి",
  "Other denomination": "a catch-all, not a denomination; ఇతర చర్చి says 'some other church'",
};

export const CHRISTIAN_DENOMINATIONS: string[] = sortUniqueOptions([
  "Baptist", "Born Again", "Brethren", "Church of God", "CSI", "Lutheran (AELC)",
  "Methodist", "Other denomination", "Pentecostal", "Roman Catholic",
  "Salvation Army", "Seventh-day Adventist",
]);

export const MUSLIM_SUBCASTES: Record<string, string[]> = (() => {
  const map: Record<string, string[]> = {};
  MUSLIM_COMMUNITIES_DETAILED.forEach((c) => { map[c.en] = c.subcastes; });
  return map;
})();

export const CASTES: string[] = sortUniqueOptions(CASTES_DETAILED.map((c) => c.en));

/* Community name -> Telugu spelling, from caste-names.ts.
   The JSON is the only place a spelling is written now. This map used to be assembled
   here from a hardcoded block plus CASTES_DETAILED, which is how "Mangali" came to be
   shown as the Telugu name of Nayee Brahmin - a different community that has its own
   entry in the same map. A member who registered as Mangali was being told, in Telugu,
   that they were someone else.
   Entries the owner has not yet confirmed as a native speaker are listed in the file's
   "provisional" block and exported below, so a later reader can see which spellings are
   settled and which are waiting on that check. */
/* Community name -> Telugu spelling, inline rather than a .json import: three static
 * guards import this module through Node's own ESM loader, and a JSON import needs an
 * import attribute there, so the data file would decide whether test:community can run.
 * Entries in provisional are plausible transliterations the owner has not yet confirmed
 * as a native speaker; they are marked so "settled" and "waiting on his check" are
 * distinguishable where the names are defined, not only in a report. */
export const CASTE_NAMES = {
  /* The note that used to sit inside each value lives here, beside it. A Telugu value
     holds only Telugu: an English annotation inside a value is one spread away from
     rendering to a member as their community's name, in Telugu script, which is the
     worst possible version of the defect this file already fixed once. */
  "provisional_notes": {
    "Agnikula Kshatriya": "transliteration, unconfirmed by the native check",
    "Kshatriya": "transliteration, unconfirmed by the native check",
    "Valmiki": "transliteration, unconfirmed by the native check",
    "Mangali": "transliteration, unconfirmed by the native check; was నాయీ బ్రాహ్మణ, a different community",
    "Vysya": "transliteration, unconfirmed by the native check; was ఆర్య వైశ్య, a community inside Vysya",
    "Viswakarma": "transliteration, unconfirmed by the native check; was విశ్వబ్రాహ్మణ, a community inside Viswakarma"
  },
  "provisional": {
    "Agnikula Kshatriya": "అగ్నికుల క్షత్రియ",
    "Kshatriya": "క్షత్రియ",
    "Valmiki": "వాల్మీకి",
    "Mangali": "మంగలి",
    "Vysya": "వైశ్య",
    "Viswakarma": "విశ్వకర్మ"
  },
  "preference_labels": [
    "Intercaste"
  ],
  "communities": {
    "Other / self-described": "ఇతర / స్వయంగా పేర్కొన్న సమాజం",
    "Adi Andhra": "ఆది ఆంధ్ర",
    "Agnikula Kshatriya": "అగ్నికుల క్షత్రియ",
    "Are Katika": "ఆరెకటిక",
    "Arya Vysya": "ఆర్య వైశ్య",
    "Balija": "బలిజ",
    "Bengali": "బెంగాలీ",
    "Bestha": "బెస్త",
    "Bhatraju": "భట్రాజు",
    "Bondili": "బొందిలి",
    "Boya": "బోయ",
    "Brahmin": "బ్రాహ్మణ",
    "Caste No Bar": "కుల పట్టింపు లేదు",
    "Chaush": "చౌష్",
    "Converted Christian": "మతం మారిన క్రైస్తవులు",
    "Dasari": "దాసరి",
    "Devanga": "దేవాంగ",
    "Dudekula": "దూదేకుల",
    "Gandla": "గాండ్ల",
    "Gavara": "గవర",
    "Gond": "గోండ",
    "Goud": "గౌడ్",
    "Gujarati": "గుజరాతీ",
    "Intercaste": "కుల పట్టింపు లేదు",
    "Jalari": "జాలరి",
    "Jangam": "జంగం",
    "Jogi": "జోగి",
    "Kalinga": "కాళింగ",
    "Kamma": "కమ్మ",
    "Kapu": "కాపు",
    "Koppula Velama": "కొప్పుల వెలమ",
    "Koya": "కోయ",
    "Kshatriya": "క్షత్రియ",
    "Kummara": "కుమ్మరి",
    "Kuruba": "కురుబ",
    "Labbai": "లబ్బాయి",
    "Lambada": "లంబాడి",
    "Lingayat": "లింగాయత",
    "Madiga": "మాదిగ",
    "Mala": "మాల",
    "Mangali": "మంగలి",
    "Marathi": "మరాఠీ",
    "Marwari": "మార్వాడీ",
    "Medari": "మేదరి",
    "Meru": "మేరు",
    "Mudiraj": "ముదిరాజ్",
    "Mughal": "మొఘల్",
    "Munnuru Kapu": "మున్నూరు కాపు",
    "Nadar": "నాదార్",
    "Nair": "నాయర్",
    "Nayee Brahmin": "నాయీ బ్రాహ్మణ",
    "Odia": "ఒడియా",
    "Other Christian": "ఇతర క్రైస్తవ",
    "Other Muslim": "ఇతర ముస్లిం",
    "Padmashali": "పద్మశాలి",
    "Pathan": "పఠాన్",
    "Perika": "పెరిక",
    "Punjabi": "పంజాబీ",
    "Qureshi": "ఖురేషి",
    "Rajaka": "రజక",
    "Raju": "రాజు",
    "Reddy": "రెడ్డి",
    "SC Others": "ఇతర SC సమాజాలు",
    "ST Others": "ఇతర ST తెగలు",
    "Sheikh": "షేక్",
    "Siddi": "సిద్ధి",
    "Srisayana": "శ్రీశయన",
    "Syed": "సయ్యద్",
    "Telaga": "తెలగ",
    "Togata": "తొగట",
    "Uppara": "ఉప్పర",
    "Vadabalija": "వాడబలిజ",
    "Vaddera": "వడ్డెర",
    "Valmiki": "వాల్మీకి",
    "Velama": "వెలమ",
    "Viswabrahmin": "విశ్వబ్రాహ్మణ",
    "Viswakarma": "విశ్వకర్మ",
    "Vokkaliga": "వొక్కలిగ",
    "Vysya": "వైశ్య",
    "Yadav": "యాదవ",
    "Yadava": "యాదవ"
  }
} as const;

export const CASTE_TELUGU: Record<string, string> = { ...CASTE_NAMES.communities };
export const CASTE_NAMES_PROVISIONAL: Record<string, string> = { ...CASTE_NAMES.provisional };
export const CASTE_NAMES_PROVISIONAL_NOTES: Record<string, string> = { ...CASTE_NAMES.provisional_notes };

// Labels retired from the offered lists on 25 December 2026, each mapped to the
// label that survives. The picker's search reads this, so a member who types the
// old spelling still finds their community; the server accepts the old label on
// save (backend/community_catalog.py RETIRED_SPELLINGS holds the mapping and the
// sources). Moghal/Shaik/Sayyad/Labbi are one word spelled twice; Noorbasha is a
// second NAME for Dudekula, not a spelling of it.
export const RETIRED_COMMUNITY_SPELLINGS: Record<string, string[]> = {
  Mughal: ["Moghal"],
  Sheikh: ["Shaik"],
  Syed: ["Sayyad"],
  Labbai: ["Labbi"],
  Dudekula: ["Noorbasha"],
};

export const CASTE_SUBCASTES: Record<string, string[]> = (() => {
  const map: Record<string, string[]> = {};
  CASTES_DETAILED.forEach((c) => { map[c.en] = c.subcastes; });
  // backwards compat aliases
  map["Vysya"] = map["Arya Vysya"];
  map["Valmiki"] = map["Boya"];
  map["Kshatriya"] = map["Raju"];
  map["Agnikula Kshatriya"] = map["Vadabalija"];
  map["Vadde"] = map["Vaddera"];
  map["Viswakarma"] = map["Viswabrahmin"];
  map["Yadav"] = map["Yadava"];
  map["Mangali"] = map["Nayee Brahmin"];
  return map;
})();

export const RELIGIONS = ["Hindu", "Muslim", "Christian"] as const;

/** Religion names as a Telugu page writes them; the directory prints these on every card. */
export const RELIGION_TELUGU: Record<string, string> = {
  Hindu: "హిందూ",
  Muslim: "ముస్లిం",
  Christian: "క్రైస్తవ",
};

/** Locally bundled fallback while the community list API is unavailable. */
export const COMMUNITIES_BY_RELIGION: Record<string, string[]> = {
  Hindu: sortUniqueOptions([...CASTES, "Agnikula Kshatriya", "Dasari", "Jalari", "Jogi", "Kshatriya",
    "Mangali", "Vadabalija", "Valmiki", "Viswakarma", "Vysya", "Yadav", OTHER_COMMUNITY_OPTION]),
  Muslim: sortUniqueOptions(["Caste No Bar", "Chaush", "Dudekula", "Labbai", "Mughal", "Other Muslim", "Pathan", "Qureshi", "Sheikh", "Siddi", "Syed", OTHER_COMMUNITY_OPTION]),
  // No Kamma: see the note above CHRISTIAN_COMMUNITIES_DETAILED.
  Christian: sortUniqueOptions(["Caste No Bar", "Converted Christian", "Madiga", "Mala", "Other Christian", "Reddy", OTHER_COMMUNITY_OPTION]),
};

const CATALOGUE_BY_RELIGION: Record<string, CasteInfo[]> = {
  Hindu: CASTES_DETAILED,
  Muslim: MUSLIM_COMMUNITIES_DETAILED,
  Christian: CHRISTIAN_COMMUNITIES_DETAILED,
};

/** A registration option that is an alias of a catalogued community (Vysya, Yadav,
 *  Valmiki...) still gets its own card, with the alias's Telugu label and list. */
function registrationEntry(religion: string, name: string): CasteInfo & { religion: string } {
  const known = CATALOGUE_BY_RELIGION[religion].find((community) => community.en === name);
  if (known) return { ...known, religion };
  const te = CASTE_TELUGU[name] || name;
  return { en: name, te, display: `${te} (${name})`, subcastes: CASTE_SUBCASTES[name] || [], religion };
}

/**
 * Every registration community, tagged with the religion that offers it.
 *
 * Built from COMMUNITIES_BY_RELIGION rather than from the catalogues alone, so the
 * directory lists exactly what registration offers and the counts on the page match
 * /api/castes. The self-described option closes each religion's block: a generic
 * "none of these" is the last thing a member should read, not the first.
 */
// A member scanning for their own community should not read past a no-preference
// option first, so the generic entries close each block in this order. The
// registration lists and the API stay alphabetical; this is display order only.
export const GENERIC_COMMUNITY_ORDER: string[] = [
  "Caste No Bar",
  "Other Muslim",
  "Other Christian",
  OTHER_COMMUNITY_OPTION,
];

export function genericCommunityRank(name: string): number {
  const index = GENERIC_COMMUNITY_ORDER.indexOf(name);
  return index === -1 ? -1 : index;
}

export const REGISTRATION_COMMUNITIES: Array<CasteInfo & { religion: string }> = (
  ["Hindu", "Muslim", "Christian"] as const
).flatMap((religion) => {
  const entries = COMMUNITIES_BY_RELIGION[religion].map((name) => registrationEntry(religion, name));
  const named = entries.filter((entry) => genericCommunityRank(entry.en) === -1);
  const generic = entries
    .filter((entry) => genericCommunityRank(entry.en) !== -1)
    .sort((a, b) => genericCommunityRank(a.en) - genericCommunityRank(b.en));
  return [...named, ...generic];
});

export const MOTHER_TONGUES = ["Telugu", "Urdu", "Hindi", "Tamil", "Kannada", "English", "Other"];

export const HEIGHTS = [
  '4\'8"', '4\'9"', '4\'10"', '4\'11"', '5\'0"', '5\'1"', '5\'2"', '5\'3"', '5\'4"', '5\'5"',
  '5\'6"', '5\'7"', '5\'8"', '5\'9"', '5\'10"', '5\'11"', '6\'0"', '6\'1"', '6\'2"', '6\'3"',
  '6\'4"', '6\'5"', '6\'6"',
];

export const WEIGHTS = Array.from({ length: 61 }, (_, i) => `${40 + i}kg`);

export const MARITAL_STATUSES = ["Pelli Kaledu", "Widow", "Widower", "Divorced", "Awaiting Divorce", "Separated"] as const;
export const MARITAL_STATUS_FILTER_OPTIONS = [
  { value: "Pelli Kaledu", en: "Never married", te: "పెళ్లి కాలేదు" },
  { value: "Divorced", en: "Divorced", te: "విడాకులు తీసుకున్నవారు" },
  { value: "Widow", en: "Widow", te: "వితంతువు" },
  { value: "Widower", en: "Widower", te: "విధురుడు" },
  { value: "Awaiting Divorce", en: "Awaiting divorce", te: "విడాకుల కోసం ఎదురుచూస్తున్నారు" },
  { value: "Separated", en: "Separated", te: "విడిగా ఉంటున్నారు" },
] as const;
export const CHILDREN_OPTIONS = ["None", "1", "2", "3", "4+"] as const;
export const CHILDREN_FILTER_OPTIONS = [
  { value: "", en: "All", te: "అన్నీ" },
  { value: "None", en: "No children", te: "పిల్లలు లేరు" },
  { value: "1", en: "1 child", te: "1 బాబు / పాప" },
  { value: "2", en: "2 children", te: "2 పిల్లలు" },
  { value: "3+", en: "3 or more children", te: "3 లేదా అంతకంటే ఎక్కువ పిల్లలు" },
] as const;

export function heightLabel(h: string, te = false): string {
  const m = /^(\d)'(\d{1,2})"?$/.exec((h || "").trim());
  if (!m) return h;
  const cm = Math.round(Number(m[1]) * 30.48 + Number(m[2]) * 2.54);
  // The unit words are the part a member reads, so a Telugu page says them in Telugu. Feet and
  // inches are the spoken units here; centimetres are the bracketed conversion, as on the English
  // side. The second argument defaults to false so every existing caller keeps its English text.
  return te
    ? `${m[1]} అడుగులు ${m[2]} అంగుళాలు (${cm} సెం.మీ)`
    : `${m[1]} ft ${m[2]} in (${cm} cm)`;
}

export const FAMILY_TYPES = ["Nuclear", "Joint"];
export const FAMILY_STATUSES = ["Middle Class", "Upper Middle Class", "Rich / Affluent (Elite)"];
export const FAMILY_VALUES = ["Traditional", "Moderate", "Liberal"];
export const BODY_TYPES = ["Slim", "Average", "Athletic", "Heavy"];
export const COMPLEXIONS = ["Very Fair", "Fair", "Wheatish", "Wheatish Brown", "Dark"];
export const BLOOD_GROUPS = ["A+", "A-", "B+", "B-", "O+", "O-", "AB+", "AB-"];
export const PHYSICAL_STATUS = ["Normal", "Physically Challenged"];
export const OCCUPATIONS = ["Farmer", "Business", "Govt Employee", "Private Employee", "Teacher",
  "Housewife", "Retired", "Daily Wage", "Driver", "Other"];

export function ageFromDob(dob: string): number | null {
  if (!dob) return null;
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(dob);
  if (!match) return null;
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const birth = new Date(year, month - 1, day);
  if (birth.getFullYear() !== year || birth.getMonth() !== month - 1 || birth.getDate() !== day) return null;
  const today = new Date();
  let age = today.getFullYear() - year;
  if (today.getMonth() < month - 1 || (today.getMonth() === month - 1 && today.getDate() < day)) age -= 1;
  return age >= 0 && age < 120 ? age : null;
}

export function maxDobForAge(minAge: number): string {
  const d = new Date();
  d.setFullYear(d.getFullYear() - Math.max(0, Math.floor(minAge)));
  const local = new Date(d.getTime() - d.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 10);
}

export function maxDobFor18(): string {
  return maxDobForAge(18);
}

export async function compressImage(file: File, maxDim = 1200, quality = 0.85): Promise<File> {
  try {
    if (!file.type.startsWith("image/") || typeof document === "undefined") return file;
    const bitmap = await createImageBitmap(file);
    const scale = Math.min(1, maxDim / Math.max(bitmap.width, bitmap.height));
    const w = Math.round(bitmap.width * scale);
    const h = Math.round(bitmap.height * scale);
    const canvas = document.createElement("canvas");
    canvas.width = w; canvas.height = h;
    const ctx = canvas.getContext("2d");
    if (!ctx) return file;
    ctx.drawImage(bitmap, 0, 0, w, h);
    const blob: Blob | null = await new Promise((res) => canvas.toBlob(res, "image/jpeg", quality));
    if (!blob || blob.size >= file.size) return file;
    return new File([blob], file.name.replace(/\.\w+$/, "") + ".jpg", { type: "image/jpeg" });
  } catch {
    return file;
  }
}

// 🏛️ FIX: card/profile UI lo state eppudu raw code ("TS"/"AP") laaga kanipinchakunda,
// full name ("Telangana" / "Andhra Pradesh") neatga top-right badge la chupinchadaniki
// shared helper — matches, second-marriage, search/profile anni chota consistent.
const STATE_FULL_NAME: Record<string, { te: string; en: string }> = {
  TS: { te: "తెలంగాణ", en: "Telangana" },
  TG: { te: "తెలంగాణ", en: "Telangana" },
  TELANGANA: { te: "తెలంగాణ", en: "Telangana" },
  AP: { te: "ఆంధ్రప్రదేశ్", en: "Andhra Pradesh" },
  "ANDHRA PRADESH": { te: "ఆంధ్రప్రదేశ్", en: "Andhra Pradesh" },
};

export function stateFullName(stateRaw?: string | null, te: boolean = true): string {
  const key = String(stateRaw || "TS").trim().toUpperCase();
  const hit = STATE_FULL_NAME[key];
  if (hit) return te ? hit.te : hit.en;
  return String(stateRaw || (te ? "తెలంగాణ" : "Telangana"));
}

// Marital-status values exist in legacy Romanized Telugu, English, and Telugu
// script. Keep first-marriage checks centralized so dependent fields/filters do
// not accidentally treat "Never married" as a second-marriage status.
const FIRST_MARRIAGE_STATUSES = new Set([
  "pelli kaledu",
  "pelli kaaledu",
  "pelli kaledhu",
  "pelli kaaledhu",
  "pelli kaledu / first marriage",
  "never married",
  "never married / first marriage",
  "never married first marriage",
  "unmarried",
  "not married",
  "single",
  "first marriage",
  "పెళ్లి కాలేదు",
  "పెళ్లికాలేదు",
]);

function normalizedMaritalStatusText(maritalStatus?: string | null): string {
  return String(maritalStatus || "").normalize("NFKC").trim().toLowerCase()
    .replace(/[_\u2010-\u2015-]+/g, " ")
    .replace(/\s*\/\s*/g, " / ")
    .replace(/\s+/g, " ");
}

export function isNeverMarriedStatus(maritalStatus?: string | null): boolean {
  return FIRST_MARRIAGE_STATUSES.has(normalizedMaritalStatusText(maritalStatus));
}

export function normalizeMaritalStatus(maritalStatus?: string | null): string {
  const value = normalizedMaritalStatusText(maritalStatus);
  if (!value) return "";
  if (isNeverMarriedStatus(value)) return "never married";
  if (/(await|pending|నిరీక్షణ|ఎదురుచూస్త)/.test(value)) return "awaiting divorce";
  if (/(divorc|విడాకుల|విడాకు)/.test(value)) return "divorced";
  if (/(widow|widower|widowed|vidhava|vidhavudu|vidhurudu|vithanthuvu|వితంతు|విధురు)/.test(value)) return "widowed";
  if (/(separat|విడిగా)/.test(value)) return "separated";
  return value;
}

export function isSecondMarriageStatus(maritalStatus?: string | null): boolean {
  const value = String(maritalStatus || "").normalize("NFKC").trim();
  return Boolean(value) && !isNeverMarriedStatus(value);
}

export function secondMarriageLabel(maritalStatus: string, te: boolean = true): string {
  const v = String(maritalStatus || "").toLowerCase();
  if (v.includes("widow")) return te ? "🕊️ వితంతువు/విధురుడు — 2వ వివాహం" : "🕊️ Widowed — 2nd Marriage";
  if (v.includes("divorc") || v.includes("విడాకులు")) return te ? "🕊️ విడాకులు — 2వ వివాహం" : "🕊️ Divorced — 2nd Marriage";
  if (v.includes("separat")) return te ? "🕊️ విడిపోయారు — 2వ వివాహం" : "🕊️ Separated — 2nd Marriage";
  return te ? `💍 2వ వివాహం (${maritalStatus})` : `💍 2nd Marriage (${maritalStatus})`;
}
