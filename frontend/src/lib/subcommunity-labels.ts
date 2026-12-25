/**
 * What a card prints for a sub-community, in Telugu or in English.
 *
 * The map is the same one backend/subcommunity_labels.py holds; that file is the
 * authority and backend/test_subcommunity_labels.py fails if the two drift apart.
 * It is duplicated here rather than fetched because a profile card has to render
 * with no network, the way the rest of telugu-data.ts does.
 *
 * Three rules, in order:
 *   1. A row with a Telugu value prints it.
 *   2. A row that is still its own English label prints English. 31 of 197 values
 *      have no acceptable Telugu source yet, and a blank or a guess would be worse.
 *   3. A composed row (branch plus parent, joined by us) prints English on a surface
 *      that leaves the site, unless the caller says otherwise. A share card that
 *      prints a name we built ourselves puts that name in front of a family.
 */

/** Parent community -> sub-community value -> what to print. */
export const SUBCOMMUNITY_TELUGU: Record<string, Record<string, string>> = {
  "Adi Andhra": {
    "Adi Dravida": "ఆది ద్రవిడ",
    "Arundhatiya": "అరుంధతీయ",
    "Arwa Mala": "అరవమాల",
    "Relli": "రెల్లి",
  },
  "Are Katika": {
    "Are Katika": "ఆరెకటిక",
    "Suryavamsi Katika": "ఆరె సూర్యవంశి",
  },
  "Arya Vysya": {
    "Arya Vysya": "ఆర్య వైశ్య",
    "Beri Vysya": "బేరి వైశ్య",
    "Kalinga Vysya": "కళింగ వైశ్య",
    "Kanyaka Parameswari": "కన్యకా పరమేశ్వరి",
    "Komati": "కోమటి",
    "Sadhu Chetty": "సాధు చెట్టి",
    "Trivarnika Vysya": "Trivarnika Vysya",
  },
  // Muslim sub-community values. Source and the two-form rule are recorded in
  // backend/subcommunity_labels.py, which is the authority for this map.
  "Dudekula": {
    "Laddaf": "లద్దాఫ్",
    "Pinjari": "పింజారి",
  },
  "Qureshi": {
    "Khasab": "ఖసబ్",
  },
  "Siddi": {
    "Habshi": "హబ్షి",
    "Yaba": "యాబ",
  },
  "Balija": {
    "Gajula Balija": "గాజుల బలిజ",
    "Lingadhari Balija": "Lingadhari Balija",
    "Raju Balija": "Raju Balija",
    "Sadhu Balija": "Sadhu Balija",
    "Setti Balija": "శెట్టిబలిజ",
    "Surya Balija": "సూర్యబలిజ",
  },
  "Bestha": {
    "Gangaputra": "గంగపుత్ర",
    "Gundla": "గూండ్ల",
    "Jalari": "జాలరి",
    "Kabbili": "Kabbili",
  },
  "Bhatraju": {
    "Bhatraju": "భట్రాజు",
  },
  "Bondili": {
    "Bondili Rajput": "బొందిలి రాజపుత్ర",
  },
  "Boya": {
    "Boya": "బోయ",
    "Nayak": "నాయక్",
    "Talari": "తలారి",
    "Valmiki": "వాల్మీకి",
  },
  "Brahmin": {
    "Dravida Brahmin": "ద్రావిడ బ్రాహ్మణ",
    "Golconda Vyapari": "గోల్కొండ వ్యాపారి",
    "Iyer": "అయ్యర్",
    "Karnakammalu": "కరణకమ్ములు",
    "Madhwa": "మధ్వ",
    "Niyogi Brahmin (Aruvela)": "ఆరువెల నియోగి",
    "Niyogi Brahmin (Nandavarika)": "నందవరీక నియోగి",
    "Niyogi Brahmin (Prathamasaki)": "ప్రథమశాఖి",
    "Sistla": "Sistla",
    "Smartha": "స్మార్త",
    "Sri Vaishnava (Iyengar)": "శ్రీ వైష్ణవ",
    "Vaidiki Brahmin (Kasalanadu)": "కాసనాట్లు",
    "Vaidiki Brahmin (Mulakanadu)": "ములకనాడు వైదిక బ్రాహ్మణ",
    "Vaidiki Brahmin (Telaganya)": "తెలగాణ్య వైదిక బ్రాహ్మణ",
    "Vaidiki Brahmin (Velanadu)": "వేలనాడు వైదిక బ్రాహ్మణ",
    "Vaidiki Brahmin (Venginadu)": "వేంగినాడు వైదిక బ్రాహ్మణ",
  },
  "Devanga": {
    "Devanga Chettiar": "దేవాంగ చెట్టియార్",
    "Hatagar": "Hatagar",
  },
  "Gandla": {
    "Telikula": "తెలికుల",
    "Vaniyan": "Vaniyan",
  },
  "Gavara": {
    "Gavara": "గవర",
    "Gavara Komati": "గవర కోమటి",
  },
  "Gond": {
    "Muria": "Muria",
    "Naikpod": "నాయకపోడు",
    "Rajgond": "రాజ్ గోండ్",
  },
  "Goud": {
    "Ediga": "ఈడిగ",
    "Gamalla": "గమల్ల",
    "Gouda": "గౌడ",
    "Idiga": "ఈడిగ",
    "Kalalee": "కలలీ",
    "Kavali": "కావలి",
    "Settibalija Goud": "శెట్టిబలిజ గౌడ",
  },
  "Intercaste": {
    "Caste No Bar": "కుల పట్టింపు లేదు",
    "Intercaste": "కుల పట్టింపు లేదు",
  },
  "Jangam": {
    "Silavanth": "Silavanth",
    "Veerasaiva Jangam": "వీరశైవ జంగం",
  },
  "Kalinga": {
    "Buragam Kalinga": "బోరగాన కాళింగ",
    "Pandava Kalinga": "Pandava Kalinga",
  },
  "Kamma": {
    "Chinna Kamma": "చిన్న కమ్మ",
    "Choudary": "చౌదరి",
    "Chowdary": "చౌదరి",
    "Gampa Kamma": "Gampa Kamma",
    "Godachati Kamma": "Godachati Kamma",
    "Illuvellani Kamma": "Illuvellani Kamma",
    "Pedda Kamma": "పెద్ద కమ్మ",
  },
  "Kapu": {
    "Ontari": "ఒంటరి",
    "Palli Kapu": "పల్లికాపు",
    "Turupu Kapu": "తూర్పు కాపు",
  },
  "Koppula Velama": {
    "Koppula Velama": "కొప్పుల వెలమ",
  },
  "Koya": {
    "Gutti Koya": "గుత్తికోయ",
    "Koitur": "Koitur",
    "Raja Koya": "రాచకోయ",
  },
  "Kummara": {
    "Kulala": "కులాల",
    "Kumbhar": "కుమ్మరి",
    "Salivahana": "శాలివాహన",
  },
  "Kuruba": {
    "Gorrela Kuruba": "గొర్రెల కురుబ",
    "Hattikankana": "Hattikankana",
    "Kuruva": "కురువ",
    "Unnikankana": "Unnikankana",
  },
  "Lambada": {
    "Banjara": "బంజార",
    "Gor": "గోర్",
    "Lambadi": "లంబాడి",
    "Lambani": "లంబాణి",
    "Sugali": "సుగాలి",
  },
  "Lingayat": {
    "Banajiga": "బనజిగ",
    "Panchamasali": "పంచమశాలి",
    "Sadar": "Sadar",
    "Veerasaiva Lingayat": "వీరశైవ లింగాయత",
  },
  "Madiga": {
    "Bavuri": "బావురి",
    "Madiga Dasari": "Madiga Dasari",
    "Madiga Dasu": "మాదిగదాసు",
    "Mashteen": "మష్తి",
    "Sindhollu": "సిందోళ్ళు",
  },
  "Mala": {
    "Mala Ayawaru": "Mala Ayawaru",
    "Mala Dasari": "మాలదాసరి",
    "Mala Jangam": "మాల జంగం",
    "Reddi Mala": "రెడ్డి మాల",
    "Sarindla": "Sarindla",
  },
  "Medari": {
    "Mahendra": "మహేంద్ర",
    "Medari": "మేదరి",
  },
  "Meru": {
    "Meru Darji": "మేరు దర్జీ",
    "Namdev Darji": "Namdev Darji",
    "Shimpi": "Shimpi",
  },
  "Mudiraj": {
    "Bant": "Bant",
    "Mudiraju": "ముదిరాజు",
    "Mutrasi": "ముత్రాసి",
    "Palegarlu": "పాలేగారు",
    "Tenugollu": "తెనుగొల్లు",
  },
  "Munnuru Kapu": {
    "Munnuru": "మున్నూరు",
    "Munnurukapu Patel": "మున్నూరు కాపు పటేల్",
  },
  "Nayee Brahmin": {
    "Dhanujaya": "Dhanujaya",
    "Mangali": "మంగలి",
    "Nayi-Brahmin": "నాయి బ్రాహ్మణ",
  },
  "Padmashali": {
    "Karna Bhakthulu": "కర్ణభక్తులు",
    "Padmasali": "పద్మసాలి",
    "Pattusali": "పట్టుశాలి",
    "Sali": "శాలి",
    "Senapathula": "సేనాపతులు",
    "Swakula Sali": "స్వాకులశాలి",
    "Thogata": "తొగట శాలి",
  },
  "Perika": {
    "Puragiri Kshatriya": "పురగిరి క్షత్రియ",
  },
  "Rajaka": {
    "Chakali": "చాకలి",
    "Dhobi": "Dhobi",
    "Madivala": "మడివాల",
  },
  "Raju": {
    "Chandra Vamsam": "చంద్రవంశం",
    "Kshatriya": "క్షత్రియ",
    "Rajulu": "రాజులు",
    "Surya Vamsam": "సూర్యవంశం",
    "Vanniyar Raju": "Vanniyar Raju",
  },
  "Reddy": {
    "Ayodhyanagar Reddy": "అయోధ్య రెడ్డి",
    "Chitteti Reddy": "చిట్టెపు",
    "Deshathi Reddy": "దేసట్టి",
    "Ganjam Reddy": "Ganjam Reddy",
    "Gudati Reddy": "గుడాటి రెడ్డి",
    "Konda Reddy": "కొండ రెడ్డి",
    "Motati Reddy": "మోటాటి",
    "Neravati Reddy": "నెరవాటి",
    "Pakanati Reddy": "పాకనాటి రెడ్డి",
    "Pedakanti Reddy": "పెడకంటి రెడ్డి",
    "Pokanati Reddy": "పోకనాటి రెడ్డి",
    "Renati Reddy": "రేనాటి రెడ్డి",
    "Velnati Reddy": "వెలనాటి రెడ్డి",
  },
  "SC Others": {
    "Bindla": "బైండ్ల",
    "Chamar": "చమర్",
    "Dandasi": "దండాసి",
    "Samban": "Samban",
  },
  "ST Others": {
    "Andh": "అంద్",
    "Bagata": "భగత",
    "Chenchu": "చెంచు",
    "Konda Reddi": "కొండరెడ్డి",
    "Savara": "సవర",
    "Yanadi": "యానాది",
    "Yerukula": "ఎరుకల",
  },
  "Srisayana": {
    "Segidi": "సెగిడి",
  },
  "Telaga": {
    "Kamma Telaga": "కమ్మ తెలగ",
    "Penta Telaga": "Penta Telaga",
    "Telaga": "తెలగ",
  },
  "Togata": {
    "Togata Kshatriya": "తొగట క్షత్రియ",
    "Togataveera": "తొగటవీర",
  },
  "Uppara": {
    "Chetti Uppara": "చెట్టి ఉప్పర",
    "Sagara": "సగర",
  },
  "Vaddera": {
    "Bandi Vaddera": "బండి వడ్డెర",
    "Odde": "ఒడ్డె",
    "Rathi Vaddera": "రాతి వడ్డెర",
    "Uppu Vaddera": "ఉప్పు వడ్డెర",
  },
  "Velama": {
    "Adi Velama": "ఆది వెలమ",
    "Koppula Velama": "కొప్పుల వెలమ",
    "Padma Velama": "పద్మ వెలమ",
    "Velama Dora": "వెలమ దొర",
  },
  "Viswabrahmin": {
    "Achari": "ఆచారి",
    "Ausula / Silpi (Sculptor)": "ఔసుల / శిల్పి",
    "Kammari (Blacksmith)": "కమ్మరి",
    "Kamsali (Gold)": "కంసాలి",
    "Kanchari (Bronze)": "కంచరి",
    "Vadla / Vadrangi (Carpenter)": "వడ్ల / వడ్రంగి",
    "Viswabrahmana": "విశ్వబ్రాహ్మణ",
  },
  "Yadava": {
    "Ala Golla": "ఆల గొల్ల",
    "Golla": "గొల్ల",
    "Gopala": "Gopala",
    "Karna Golla": "కర్ణ గొల్ల",
    "Kuruma": "కురుమ",
    "Puja Golla": "పూజ గొల్ల",
    "Yerra Golla": "ఎర్ర గొల్ల",
  },
};

/** Rows that are branch plus parent, joined by us rather than quoted from a source. */
export const COMPOSED: ReadonlySet<string> = new Set([
  "Niyogi Brahmin (Nandavarika)",
  "Vaidiki Brahmin (Kasalanadu)",
  "Vaidiki Brahmin (Mulakanadu)",
  "Vaidiki Brahmin (Telaganya)",
  "Vaidiki Brahmin (Velanadu)",
  "Vaidiki Brahmin (Venginadu)",
  // Chitteti, Deshathi, Motati and Neravati were composed when this set was written and
  // are not any more: their values are the branch word on its own, each attested in a
  // source, so nothing of ours is in the string. They came out because the category
  // stopped being true of them, not because the risk changed. What is left here is where
  // we joined the branch to రెడ్డి.
  "Gudati Reddy",
  "Pakanati Reddy",
  "Pedakanti Reddy",
  "Pokanati Reddy",
  "Renati Reddy",
  "Velnati Reddy",
]);

export interface SubCommunityLabelOptions {
  /** Render Telugu. False returns the catalogue value untouched. */
  telugu: boolean;
  /** Allow a composed row on a surface that leaves the site. Default true. */
  allowComposed?: boolean;
}

/**
 * The sub-community as a card prints it.
 *
 * The parent is part of the lookup because three values sit under two parents
 * (Koppula Velama, Raju (Any), Velama (Any)); a value-only lookup drops one of them.
 * An unknown value, a member's self-described label, or a row with no Telugu yet comes
 * back unchanged. Nothing here ever returns an empty string.
 */
export function subcommunityLabel(
  caste: string | null | undefined,
  subCaste: string | null | undefined,
  { telugu, allowComposed = true }: SubCommunityLabelOptions,
): string {
  const value = String(subCaste ?? "").trim();
  if (!value || !telugu) return value;
  if (!allowComposed && COMPOSED.has(value)) return value;
  const parent = String(caste ?? "").trim();
  const exact = SUBCOMMUNITY_TELUGU[parent]?.[value];
  if (exact) return exact;
  for (const values of Object.values(SUBCOMMUNITY_TELUGU)) {
    if (values[value]) return values[value];
  }
  return value;
}
