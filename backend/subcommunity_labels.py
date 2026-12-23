"""Telugu names for the sub-community values the catalogue offers.

community_catalog.json -> hindu_subcastes is the authority for which values exist.
This module answers one question for each of them: what does the card print.

A value that maps to its own English text has no acceptable Telugu source yet, and
the card shows the gap instead of a guess. Those rows are deliberate. UNSOURCED is
derived from the map rather than written by hand, so filling one in removes it from
the set by itself, and each such row carries a comment saying why it is still English.

The register rule, applied to every name below: the everyday spoken Telugu name a
Telugu speaker would use for the community, not the Sanskritised form a list may
prefer, and not a transliteration of the English spelling through a script
converter. Where no source carries such a name, the row stays in English and says
so. A blank is a visible gap; a wrong name is an invisible claim about who people are.

No row prints a name we joined. Several catalogue values are a branch plus a parent,
and the parts are printed separately in named Telugu sources, but a joined string is a
guess with better manners: the question a member asks is not whether the two words are
real, it is whether that is what their community is called, and only a source printing
the whole name answers that. Nine rows were joined here until 23 December 2026, six
Reddy branches and three Vaidiki Brahmin branches, and all nine print English now with
the form we had in the comment beside each row. A row moves to Telugu when a source
prints the whole name, and not before.

NOT_TELUGU names the rows whose name is not Telugu in the first place: Kannada, Tamil,
Marathi and Hindi community names carried into this catalogue. English is the correct
form for those, not a gap - the Latin spelling is how the name is written when it is not
written in its own script, and a Telugu spelling of it would be our transliteration
rather than anyone's name. They are listed here so nobody reopens them as missing.

Membership means the other language is established. A row whose language is not
established stays in English without being listed here, and its comment says so: the
display is the same, the claim is smaller. Silavanth is that case.

PREFERENCE_LABELS are catalogue values that are not community names at all: the
"(Any)" catch-alls and the three region qualifiers we invented to split Kapu. They
are not in the map, and the parity test excludes them by name.

Run: python backend/test_subcommunity_labels.py
"""
from __future__ import annotations

from typing import Dict, FrozenSet, Tuple

#: Parent community -> sub-community value -> what the card prints.
SUBCASTE_TELUGU: Dict[str, Dict[str, str]] = {
    "Adi Andhra": {
        "Adi Dravida": "ఆది ద్రవిడ",  # S25
        "Arundhatiya": "అరుంధతీయ",  # S12
        "Arwa Mala": "అరవమాల",  # S25; AP SC list entry 56; the 1950 SC order writes ఆర్వ మాల
        "Relli": "రెల్లి",  # S39; Andhra Jyothy, 1 Apr 2025, "రెల్లి ఉప కులాలకు తీవ్ర అన్యాయం" - the paper names the community in Telugu
    },
    "Are Katika": {
        "Are Katika": "ఆరెకటిక",  # S1
        "Suryavamsi Katika": "ఆరె సూర్యవంశి",  # S1
    },
    "Arya Vysya": {
        "Arya Vysya": "ఆర్య వైశ్య",  # S14
        "Beri Vysya": "బేరి వైశ్య",  # S2
        "Kalinga Vysya": "కళింగ వైశ్య",  # S14
        "Kanyaka Parameswari": "కన్యకా పరమేశ్వరి",  # S29; the community's own kuladevatha, written in Telugu by the community
        "Komati": "కోమటి",  # S14
        "Sadhu Chetty": "సాధు చెట్టి",  # S2
        "Trivarnika Vysya": "త్రివర్ణిక వైశ్య",  # S14; the article carries the community as its own section heading and calls them త్రివర్ణిక వైశ్యులు in its population sentence
    },
    "Balija": {
        "Gajula Balija": "గాజుల బలిజ",  # S13
        "Lingadhari Balija": "లింగ బలిజ",  # S36; Telugu news prints the community as లింగ బలిజ (dharshininews.com, 7 Apr 2024); Linga and Lingadhari are one name, Thurston crosses Linga Balija to Lingadari
        "Raju Balija": "Raju Balija",  # no Telugu source yet
        "Sadhu Balija": "Sadhu Balija",  # no Telugu source yet
        "Setti Balija": "శెట్టిబలిజ",  # S1
        "Surya Balija": "సూర్యబలిజ",  # S1
    },
    "Bestha": {
        "Gangaputra": "గంగపుత్ర",  # S1
        "Gundla": "గూండ్ల",  # S1
        "Jalari": "జాలరి",  # S1
        "Kabbili": "Kabbili",  # no Telugu source yet
    },
    "Bhatraju": {
        "Bhatraju": "భట్రాజు",  # S1
    },
    "Bondili": {
        "Bondili Rajput": "బొందిలి రాజపుత్ర",  # S1
    },
    "Boya": {
        "Boya": "బోయ",  # S1
        "Nayak": "నాయక్",  # S40; te.wikipedia బోయ lists బోయ నాయుడు, బోయ నాయక్ లు among the ఉప కులాలు; the card prints the branch word alone
        "Talari": "తలారి",  # S1
        "Valmiki": "వాల్మీకి",  # S1
    },
    "Brahmin": {
        "Dravida Brahmin": "ద్రావిడ బ్రాహ్మణ",  # S4
        "Golconda Vyapari": "గోల్కొండ వ్యాపారి",  # S4
        "Iyer": "అయ్యర్",  # S4
        "Karnakammalu": "కరణకమ్ములు",  # S4
        "Madhwa": "మధ్వ",  # S4
        "Niyogi Brahmin (Aruvela)": "ఆరువెల నియోగి",  # S4
        "Niyogi Brahmin (Nandavarika)": "నందవరీక నియోగి",  # S35; te.wikipedia ముద్దరాజు రామన్న: "అతను నందవరీక నియోగి బ్రాహ్మణుడు" - the card prints the article's own words
        "Niyogi Brahmin (Prathamasaki)": "ప్రథమశాఖి",  # S4
        "Sistla": "Sistla",  # no Telugu source yet
        "Smartha": "స్మార్త",  # S4
        "Sri Vaishnava (Iyengar)": "శ్రీ వైష్ణవ",  # S4
        "Vaidiki Brahmin (Kasalanadu)": "కాసనాట్లు",  # S4; te.wikipedia బ్రాహ్మణ lists కాసనాట్లు among the ఉపశాఖలు; Auchithyam prints the same form
        "Vaidiki Brahmin (Mulakanadu)": "Vaidiki Brahmin (Mulakanadu)",  # still English: composed as ములకనాడు వైదిక బ్రాహ్మణ (S4 for both parts) and taken back on 23 Dec, because no source prints the joined string as a name
        "Vaidiki Brahmin (Telaganya)": "Vaidiki Brahmin (Telaganya)",  # still English: te.wikipedia బ్రాహ్మణ names తెలగాణ్యులు among the ఉపశాఖలు but never joins it to వైదికి, so it is a sibling in that list and joining it would assert a relation the source does not
        "Vaidiki Brahmin (Velanadu)": "వైదికి వెలనాడు",  # S4; the article divides వైదీకీ బ్రాహ్మణులు into "వైదికి వెలనాడు/వెలనాట్లు, వేంగినాడు/వేంగినాడ్లు, ములకనాడు/ములకనాట్లు, కోసలనాడు/కోసలనాట్లు తదితర బ్రాహ్మణులు", so this is its own joined form and not our construction
        "Vaidiki Brahmin (Venginadu)": "Vaidiki Brahmin (Venginadu)",  # still English: composed as వేంగినాడు వైదిక బ్రాహ్మణ (S4 for both parts) and taken back on 23 Dec, because no source prints the joined string as a name
    },
    "Devanga": {
        "Devanga Chettiar": "దేవాంగ చెట్టియార్",  # S1
        "Hatagar": "Hatagar",  # English is correct: a Kannada weaver name. The Telugu community is దేవాంగ, which the parent row prints; a Telugu spelling of Hatagar would be our transliteration
    },
    "Gandla": {
        "Telikula": "తెలికుల",  # S1
        "Vaniyan": "Vaniyan",  # English is correct: a Tamil trader name. The Telugu parent is గండ్ల; a Telugu spelling of Vaniyan would be our transliteration
    },
    "Gavara": {
        "Gavara": "గవర",  # S17
        "Gavara Komati": "గవర కోమటి",  # S14
    },
    "Gond": {
        "Muria": "మురియా",  # S37; Telugu news writes మురియా తెగ (Times Now Telugu, 8 Nov 2023)
        "Naikpod": "నాయకపోడు",  # S26
        "Rajgond": "రాజ్ గోండ్",  # S26
    },
    "Goud": {
        "Ediga": "ఈడిగ",  # S3
        "Gamalla": "గమల్ల",  # S3
        "Gouda": "గౌడ",  # S3
        "Idiga": "ఈడిగ",  # S3
        "Kalalee": "కలలీ",  # S3
        "Kavali": "కావలి",  # S1
        "Settibalija Goud": "శెట్టిబలిజ గౌడ",  # S3
    },
    "Intercaste": {
        "Caste No Bar": "కుల పట్టింపు లేదు",  # S17
        "Intercaste": "కుల పట్టింపు లేదు",  # S17
    },
    "Jangam": {
        "Silavanth": "Silavanth",  # English stays, but the language is unestablished: the form is Thurston's Sīlavant and nothing shows whether Telugu speakers use it. Not listed in NOT_TELUGU, because that set claims the name belongs to another language and this one claims only that we have not verified it
        "Veerasaiva Jangam": "వీరశైవ జంగం",  # S7
    },
    "Kalinga": {
        "Buragam Kalinga": "బోరగాన కాళింగ",  # S2; AP BC list writes బోరగాన కాళింగ
        "Pandava Kalinga": "Pandava Kalinga",  # no Telugu source yet
    },
    "Kamma": {
        "Chinna Kamma": "చిన్న కమ్మ",  # S4
        "Choudary": "చౌదరి",  # S4
        "Chowdary": "చౌదరి",  # S4
        "Gampa Kamma": "Gampa Kamma",  # still English: the only Telugu list of Kamma subdivisions (kammasangham.in) is a rendering of that page's English, and no other Telugu source carries గంప as a Kamma branch
        "Godachati Kamma": "Godachati Kamma",  # still English: the rendered Kamma list prints గొడజాతి where the English lists print Godachati, and no acceptable source pairs the two spellings
        "Illuvellani Kamma": "Illuvellani Kamma",  # still English: same rendered list as Gampa Kamma; no acceptable Telugu source
        "Pedda Kamma": "పెద్ద కమ్మ",  # S4
    },
    "Kapu": {
        "Ontari": "ఒంటరి",  # S1
        "Palli Kapu": "పల్లికాపు",  # S1
        "Turupu Kapu": "తూర్పు కాపు",  # S15
    },
    "Koppula Velama": {
        "Koppula Velama": "కొప్పుల వెలమ",  # S17
    },
    "Koya": {
        "Gutti Koya": "గుత్తికోయ",  # S27; BBC Telugu writes గుత్తికోయలు; the AP ST list writes కొట్టు కోయ
        "Koitur": "కోయ్తూర్",  # S38; te.wikipedia గోండు: గోండులు తమను తాము కోయ్తూర్ అని పిలుస్తారు
        "Raja Koya": "రాచకోయ",  # S9
    },
    "Kummara": {
        "Kulala": "కులాల",  # S1
        "Kumbhar": "కుమ్మరి",  # S28; AP BC list and te.wikipedia కుమ్మరి (కులం)
        "Salivahana": "శాలివాహన",  # S1
    },
    "Kuruba": {
        "Gorrela Kuruba": "గొర్రెల కురుబ",  # S16
        "Hattikankana": "హత్తికంకణ",  # S41; the article lists కురుమ/కురుబ as divided into four ఉపకులాలు and prints "హత్తికంకణ కురుమ" first of them; the card prints the branch word alone, as the Nayak row does  # English is correct: a Kannada compound (hatti, cotton; kankana, bangle). A Telugu rendering would be ours, not theirs
        "Kuruva": "కురువ",  # S31; Andhra Jyothy, 8 Jun 2026: కురువ and కురుబ named as two social groups
        "Unnikankana": "ఉన్నికంకణ",  # S41; the same sentence prints "ఉన్నికంకణ కురుమ" as the second of the four ఉపకులాలు; the card prints the branch word alone  # English is correct: the Kannada twin of the row above (unne, wool). Same reason
    },
    "Lambada": {
        "Banjara": "బంజార",  # S1
        "Gor": "గోర్",  # S33; te.wikipedia బంజారాల చరిత్ర సంస్కృతి, section గోర్ బంజారా
        "Lambadi": "లంబాడి",  # S18; one form with the hub name, per the 22 Dec ruling
        "Lambani": "లంబాణి",  # S33; same article: కర్నాటకలో లంబాణి/లంబాణీలు
        "Sugali": "సుగాలి",  # S26
    },
    "Lingayat": {
        "Banajiga": "బనజిగ",  # S8
        "Panchamasali": "పంచమశాలి",  # S8
        "Sadar": "Sadar",  # disputed: every Telugu hit is the Hyderabad Yadava festival సదర్, and ఔచిత్యమ్ (Jul 2024) lists సాదర at number 35 in its 36 Reddy శాఖలు, so this row may be filed under the wrong parent - a catalogue question, not a spelling one
        "Veerasaiva Lingayat": "వీరశైవ లింగాయత",  # S2
    },
    "Madiga": {
        "Bavuri": "బావురి",  # S25
        "Madiga Dasari": "Madiga Dasari",  # no Telugu source yet
        "Madiga Dasu": "మాదిగదాసు",  # S19
        "Mashteen": "మష్తి",  # S25
        "Sindhollu": "సిందోళ్ళు",  # S25
    },
    "Mala": {
        "Mala Ayawaru": "Mala Ayawaru",  # no Telugu source yet
        "Mala Dasari": "మాలదాసరి",  # S20
        "Mala Jangam": "మాల జంగం",  # S7
        "Reddi Mala": "రెడ్డి మాల",  # S20
        "Sarindla": "Sarindla",  # no Telugu source yet
    },
    "Medari": {
        "Mahendra": "మహేంద్ర",  # S1
        "Medari": "మేదరి",  # S1
    },
    "Meru": {
        "Meru Darji": "మేరు దర్జీ",  # S21
        "Namdev Darji": "Namdev Darji",  # English is correct: a Marathi/Hindi name from the tailor-saint. The Telugu parent is మేరు; a Telugu spelling would be our transliteration
        "Shimpi": "Shimpi",  # English is correct: Marathi शिंपी, a tailoring community. The Telugu parent is మేరు
    },
    "Mudiraj": {
        "Bant": "Bant",  # no Telugu source yet
        "Mudiraju": "ముదిరాజు",  # S2
        "Mutrasi": "ముత్రాసి",  # S2
        "Palegarlu": "పాలేగారు",  # S1
        "Tenugollu": "తెనుగొల్లు",  # S2
    },
    "Munnuru Kapu": {
        "Munnuru": "మున్నూరు",  # S1
        "Munnurukapu Patel": "మున్నూరు కాపు పటేల్",  # S1
    },
    "Nayee Brahmin": {
        "Dhanujaya": "Dhanujaya",  # no Telugu source yet
        "Mangali": "మంగలి",  # S1
        "Nayi-Brahmin": "నాయి బ్రాహ్మణ",  # S1
    },
    "Padmashali": {
        "Karna Bhakthulu": "కర్ణభక్తులు",  # S1
        "Padmasali": "పద్మసాలి",  # S5
        "Pattusali": "పట్టుశాలి",  # S1
        "Sali": "శాలి",  # S1
        "Senapathula": "సేనాపతులు",  # S1
        "Swakula Sali": "స్వాకులశాలి",  # S1
        "Thogata": "తొగట శాలి",  # S1
    },
    "Perika": {
        "Puragiri Kshatriya": "పురగిరి క్షత్రియ",  # S1
    },
    "Rajaka": {
        "Chakali": "చాకలి",  # S1
        "Dhobi": "Dhobi",  # open: sources disagree, English until the owner answers
        "Madivala": "మడివాల",  # S30; Andhra Jyothy, the Rajaka deity of that name
    },
    "Raju": {
        "Chandra Vamsam": "చంద్రవంశం",  # S1
        "Kshatriya": "క్షత్రియ",  # S17
        "Rajulu": "రాజులు",  # S17
        "Surya Vamsam": "సూర్యవంశం",  # S1
        "Vanniyar Raju": "Vanniyar Raju",  # English is correct: Vanniyar is a Tamil name; Telugu news writes it వన్నియార్ for the Tamil community, and nothing pairs that with a Raju sub-community
    },
    "Reddy": {
        "Ayodhyanagar Reddy": "అయోధ్య రెడ్డి",  # S10
        "Chitteti Reddy": "చిట్టెపు",  # S10; Auchithyam writes చిట్టెపు; చిట్టేటి circulates with no named source
        "Deshathi Reddy": "దేసట్టి",  # S10; Auchithyam writes దేసట్టి; greatreddys writes దేసటి
        "Ganjam Reddy": "Ganjam Reddy",  # no Telugu source yet
        "Gudati Reddy": "గుడాటి రెడ్డి",  # S10; the article prints the joined name in prose, "గుడాటి రెడ్డి శాఖ వారు నకిరేకల్, తుంగతుర్తి, ఆలేరు...", and its section heading is the plural గుడాటి రెడ్లు; the card prints the singular the prose uses
        "Konda Reddy": "కొండ రెడ్డి",  # S10
        "Motati Reddy": "మోటాటి",  # S10; Auchithyam prints both మొటాటి and మోటాటి; greatreddys only మోటాటి
        "Neravati Reddy": "నెరవాటి",  # S10; named-author rule: Auchithyam's form; greatreddys writes నేరేడు, which is also a village
        "Pakanati Reddy": "పాకనాటి రెడ్డి",  # S10; "పాకనాటి రెడ్డి శాఖకు చెందినవారు", and the section heading is the plural పాకనాటి రెడ్లు; the card prints the singular the prose uses
        "Pedakanti Reddy": "పెడకంటి రెడ్డి",  # S10; "పెడకంటి రెడ్డి శాఖకు చెందుతుంది", and the section heading is the plural పెడకంటి రెడ్లు; the card prints the singular the prose uses
        "Pokanati Reddy": "Pokanati Reddy",  # no source prints it joined: S10 lists పోకనాటి among bare branch names only and S11 joins పాకనాటి, వెలనాటి and రేనాటి to రెడ్లు but not పోకనాటి
        "Renati Reddy": "రేనాటి రెడ్డి",  # S11; greatreddys prints the group heading "పాకనాటి, వెలనాటి, రేనాటి రెడ్లు", so రేనాటి is joined to రెడ్లు there; the card prints the singular
        "Velnati Reddy": "వెలనాటి రెడ్డి",  # S10; "కొందరు వెళ్లి వెలనాటి రెడ్లుగా", so the article names the branch joined to రెడ్లు; the card prints the singular
    },
    "SC Others": {
        "Bindla": "బైండ్ల",  # S25; AP SC list entry 52
        "Chamar": "చమర్",  # S25
        "Dandasi": "దండాసి",  # S25
        "Samban": "Samban",  # no Telugu source yet
    },
    "ST Others": {
        "Andh": "అంద్",  # S26
        "Bagata": "భగత",  # S26
        "Chenchu": "చెంచు",  # S22
        "Konda Reddi": "కొండరెడ్డి",  # S26
        "Savara": "సవర",  # S9
        "Yanadi": "యానాది",  # S23
        "Yerukula": "ఎరుకల",  # S1
    },
    "Srisayana": {
        "Segidi": "సెగిడి",  # S1
    },
    "Telaga": {
        "Kamma Telaga": "కమ్మ తెలగ",  # S17
        "Penta Telaga": "Penta Telaga",  # no Telugu source yet
        "Telaga": "తెలగ",  # S17
    },
    "Togata": {
        "Togata Kshatriya": "తొగట క్షత్రియ",  # S1
        "Togataveera": "తొగటవీర",  # S1
    },
    "Uppara": {
        "Chetti Uppara": "చెట్టి ఉప్పర",  # S1
        "Sagara": "సగర",  # S2
    },
    "Vaddera": {
        "Bandi Vaddera": "బండి వడ్డెర",  # S1
        "Odde": "ఒడ్డె",  # S24
        "Rathi Vaddera": "రాతి వడ్డెర",  # S1
        "Uppu Vaddera": "ఉప్పు వడ్డెర",  # S1
    },
    "Velama": {
        "Adi Velama": "ఆది వెలమ",  # S1
        "Koppula Velama": "కొప్పుల వెలమ",  # S17
        "Padma Velama": "Padma Velama",  # still English: te.wikipedia వెలమ prints పద్మనాయక/పద్మనాయకులు, nothing pairs that with the catalogue's "Padma Velama", and పద్మ on its own is not attested for this community
        "Velama Dora": "వెలమ దొర",  # S1
    },
    "Viswabrahmin": {
        "Achari": "ఆచారి",  # S13
        "Ausula / Silpi (Sculptor)": "ఔసుల / శిల్పి",  # S1
        "Kammari (Blacksmith)": "కమ్మరి",  # S1
        "Kamsali (Gold)": "కంసాలి",  # S1
        "Kanchari (Bronze)": "కంచరి",  # S1
        "Vadla / Vadrangi (Carpenter)": "వడ్ల / వడ్రంగి",  # S1
        "Viswabrahmana": "విశ్వబ్రాహ్మణ",  # S1
    },
    "Yadava": {
        "Ala Golla": "ఆల గొల్ల",  # S32; te.wikipedia యాదవ, ప్రధాన యాదవ వంశాలు
        "Golla": "గొల్ల",  # S6
        "Gopala": "Gopala",  # no Telugu source yet
        "Karna Golla": "కర్ణ గొల్ల",  # S6
        "Kuruma": "కురుమ",  # S1
        "Puja Golla": "పూజ గొల్ల",  # S6
        "Yerra Golla": "ఎర్ర గొల్ల",  # S6
    },
}

#: Rows that are branch plus parent, joined by us rather than quoted from a source.

#: Catalogue values that are not community names. Excluded from the map on purpose.
PREFERENCE_LABELS: FrozenSet[str] = frozenset({
    "Adi Andhra (Any)",
    "Any",
    "Balija (Any)",
    "Bestha (Any)",
    "Bondili (Any)",
    "Boya (Any)",
    "Brahmin (Any)",
    "Devanga (Any)",
    "Gandla (Any)",
    "Gavara (Any)",
    "Gond (Any)",
    "Goud (Any)",
    "Jangam (Any)",
    "Kalinga (Any)",
    "Kamma (Any)",
    "Kapu (Any)",
    "Kapu (Coastal AP)",
    "Kapu (Rayalaseema)",
    "Kapu (Telangana)",
    "Katika (Any)",
    "Koya (Any)",
    "Kummara (Any)",
    "Kuruba (Any)",
    "Lambada (Any)",
    "Lingayat (Any)",
    "Madiga (Any)",
    "Mala (Any)",
    "Medara (Any)",
    "Meru (Any)",
    "Mudiraj (Any)",
    "Munnuru Kapu (Any)",
    "Nayee Brahmin (Any)",
    "Padmashali (Any)",
    "Perika (Any)",
    "Rajaka (Any)",
    "Raju (Any)",
    "Reddy (Any)",
    "SC Others (Any)",
    "ST Others (Any)",
    "Srisayana (Any)",
    "Telaga (Any)",
    "Togata (Any)",
    "Uppara (Any)",
    "Vaddera (Any)",
    "Velama (Any)",
    "Viswakarma (Any)",
    "Vysya (Any)",
    "Yadava (Any)",
})

#: Telugu names that two catalogue values legitimately share, and only these.
#:
#: A shared name is normally a copy-paste defect: the map is keyed by (parent, value),
#: so a row copied from its neighbour and left behind would name one community with
#: another's word, and no count anywhere would change. Three pairs share a name because
#: they ARE one name: Ediga and Idiga are two spellings of ఈడిగ, Choudary and Chowdary of
#: చౌదరి, and "Caste No Bar" and "Intercaste" are two labels for the same idea. Naming
#: them here is what makes the difference between a decision and an accident, and the
#: guard fails on any sharing that is not on this list.
SHARED_NAMES: Dict[str, Tuple[str, ...]] = {
    "ఈడిగ": ("Ediga", "Idiga"),
    "చౌదరి": ("Choudary", "Chowdary"),
    "కుల పట్టింపు లేదు": ("Caste No Bar", "Intercaste"),
}

#: Rows whose name is not Telugu, so English is correct rather than a gap. Kept as data so the
#: distinction survives: "no Telugu source" and "not a Telugu name" are different facts.
NOT_TELUGU: FrozenSet[str] = frozenset({
    "Hatagar",         # Kannada weaver    # Kannada: hatti (cotton) kankana (bangle)     # Kannada: unne (wool) kankana
    "Vaniyan",         # Tamil trader
    "Vanniyar Raju",   # Tamil Vanniyar
    "Namdev Darji",    # Marathi/Hindi, from the tailor-saint
    "Shimpi",          # Marathi tailor
})

#: Rows with no acceptable Telugu source yet, as (parent, sub-community). Derived, never hand-written.
UNSOURCED: FrozenSet[Tuple[str, str]] = frozenset(
    (parent, subcaste)
    for parent, values in SUBCASTE_TELUGU.items()
    for subcaste, telugu in values.items()
    if telugu == subcaste
)

#: Every value in the map, flattened, for the parity test.
ALL_VALUES: FrozenSet[Tuple[str, str]] = frozenset(
    (parent, subcaste)
    for parent, values in SUBCASTE_TELUGU.items()
    for subcaste in values
)

#: Whether a native Telugu speaker has read each row's printed name, and when.
#: Every row that prints Telugu must appear here, so adding a name without saying
#: whether it was read fails the suite rather than defaulting to fine. An empty
#: value means nobody has read it yet; a date means a native speaker read that name
#: on that day. The card prints the name either way - this records the review, not
#: the permission, and the count of dates is the only number worth quoting as done.
NATIVE_READ: Dict[Tuple[str, str], str] = {
    ("Adi Andhra", "Adi Dravida"): "",
    ("Adi Andhra", "Arundhatiya"): "",
    ("Adi Andhra", "Arwa Mala"): "",
    ("Adi Andhra", "Relli"): "",
    ("Are Katika", "Are Katika"): "",
    ("Are Katika", "Suryavamsi Katika"): "",
    ("Arya Vysya", "Arya Vysya"): "",
    ("Arya Vysya", "Beri Vysya"): "",
    ("Arya Vysya", "Kalinga Vysya"): "",
    ("Arya Vysya", "Kanyaka Parameswari"): "",
    ("Arya Vysya", "Komati"): "",
    ("Arya Vysya", "Sadhu Chetty"): "",
    ("Arya Vysya", "Trivarnika Vysya"): "",
    ("Balija", "Gajula Balija"): "",
    ("Balija", "Lingadhari Balija"): "",
    ("Balija", "Setti Balija"): "",
    ("Balija", "Surya Balija"): "",
    ("Bestha", "Gangaputra"): "",
    ("Bestha", "Gundla"): "",
    ("Bestha", "Jalari"): "",
    ("Bhatraju", "Bhatraju"): "",
    ("Bondili", "Bondili Rajput"): "",
    ("Boya", "Boya"): "",
    ("Boya", "Nayak"): "",
    ("Boya", "Talari"): "",
    ("Boya", "Valmiki"): "",
    ("Brahmin", "Dravida Brahmin"): "",
    ("Brahmin", "Golconda Vyapari"): "",
    ("Brahmin", "Iyer"): "",
    ("Brahmin", "Karnakammalu"): "",
    ("Brahmin", "Madhwa"): "",
    ("Brahmin", "Niyogi Brahmin (Aruvela)"): "",
    ("Brahmin", "Niyogi Brahmin (Nandavarika)"): "",
    ("Brahmin", "Niyogi Brahmin (Prathamasaki)"): "",
    ("Brahmin", "Smartha"): "",
    ("Brahmin", "Sri Vaishnava (Iyengar)"): "",
    ("Brahmin", "Vaidiki Brahmin (Kasalanadu)"): "",
    ("Brahmin", "Vaidiki Brahmin (Velanadu)"): "",
    ("Devanga", "Devanga Chettiar"): "",
    ("Gandla", "Telikula"): "",
    ("Gavara", "Gavara"): "",
    ("Gavara", "Gavara Komati"): "",
    ("Gond", "Muria"): "",
    ("Gond", "Naikpod"): "",
    ("Gond", "Rajgond"): "",
    ("Goud", "Ediga"): "",
    ("Goud", "Gamalla"): "",
    ("Goud", "Gouda"): "",
    ("Goud", "Idiga"): "",
    ("Goud", "Kalalee"): "",
    ("Goud", "Kavali"): "",
    ("Goud", "Settibalija Goud"): "",
    ("Intercaste", "Caste No Bar"): "",
    ("Intercaste", "Intercaste"): "",
    ("Jangam", "Veerasaiva Jangam"): "",
    ("Kalinga", "Buragam Kalinga"): "",
    ("Kamma", "Chinna Kamma"): "",
    ("Kamma", "Choudary"): "",
    ("Kamma", "Chowdary"): "",
    ("Kamma", "Pedda Kamma"): "",
    ("Kapu", "Ontari"): "",
    ("Kapu", "Palli Kapu"): "",
    ("Kapu", "Turupu Kapu"): "",
    ("Koppula Velama", "Koppula Velama"): "",
    ("Koya", "Gutti Koya"): "",
    ("Koya", "Koitur"): "",
    ("Koya", "Raja Koya"): "",
    ("Kummara", "Kulala"): "",
    ("Kummara", "Kumbhar"): "",
    ("Kummara", "Salivahana"): "",
    ("Kuruba", "Gorrela Kuruba"): "",
    ("Kuruba", "Hattikankana"): "",
    ("Kuruba", "Kuruva"): "",
    ("Kuruba", "Unnikankana"): "",
    ("Lambada", "Banjara"): "",
    ("Lambada", "Gor"): "",
    ("Lambada", "Lambadi"): "",
    ("Lambada", "Lambani"): "",
    ("Lambada", "Sugali"): "",
    ("Lingayat", "Banajiga"): "",
    ("Lingayat", "Panchamasali"): "",
    ("Lingayat", "Veerasaiva Lingayat"): "",
    ("Madiga", "Bavuri"): "",
    ("Madiga", "Madiga Dasu"): "",
    ("Madiga", "Mashteen"): "",
    ("Madiga", "Sindhollu"): "",
    ("Mala", "Mala Dasari"): "",
    ("Mala", "Mala Jangam"): "",
    ("Mala", "Reddi Mala"): "",
    ("Medari", "Mahendra"): "",
    ("Medari", "Medari"): "",
    ("Meru", "Meru Darji"): "",
    ("Mudiraj", "Mudiraju"): "",
    ("Mudiraj", "Mutrasi"): "",
    ("Mudiraj", "Palegarlu"): "",
    ("Mudiraj", "Tenugollu"): "",
    ("Munnuru Kapu", "Munnuru"): "",
    ("Munnuru Kapu", "Munnurukapu Patel"): "",
    ("Nayee Brahmin", "Mangali"): "",
    ("Nayee Brahmin", "Nayi-Brahmin"): "",
    ("Padmashali", "Karna Bhakthulu"): "",
    ("Padmashali", "Padmasali"): "",
    ("Padmashali", "Pattusali"): "",
    ("Padmashali", "Sali"): "",
    ("Padmashali", "Senapathula"): "",
    ("Padmashali", "Swakula Sali"): "",
    ("Padmashali", "Thogata"): "",
    ("Perika", "Puragiri Kshatriya"): "",
    ("Rajaka", "Chakali"): "",
    ("Rajaka", "Madivala"): "",
    ("Raju", "Chandra Vamsam"): "",
    ("Raju", "Kshatriya"): "",
    ("Raju", "Rajulu"): "",
    ("Raju", "Surya Vamsam"): "",
    ("Reddy", "Ayodhyanagar Reddy"): "",
    ("Reddy", "Chitteti Reddy"): "",
    ("Reddy", "Deshathi Reddy"): "",
    ("Reddy", "Gudati Reddy"): "",
    ("Reddy", "Konda Reddy"): "",
    ("Reddy", "Motati Reddy"): "",
    ("Reddy", "Neravati Reddy"): "",
    ("Reddy", "Pakanati Reddy"): "",
    ("Reddy", "Pedakanti Reddy"): "",
    ("Reddy", "Renati Reddy"): "",
    ("Reddy", "Velnati Reddy"): "",
    ("SC Others", "Bindla"): "",
    ("SC Others", "Chamar"): "",
    ("SC Others", "Dandasi"): "",
    ("ST Others", "Andh"): "",
    ("ST Others", "Bagata"): "",
    ("ST Others", "Chenchu"): "",
    ("ST Others", "Konda Reddi"): "",
    ("ST Others", "Savara"): "",
    ("ST Others", "Yanadi"): "",
    ("ST Others", "Yerukula"): "",
    ("Srisayana", "Segidi"): "",
    ("Telaga", "Kamma Telaga"): "",
    ("Telaga", "Telaga"): "",
    ("Togata", "Togata Kshatriya"): "",
    ("Togata", "Togataveera"): "",
    ("Uppara", "Chetti Uppara"): "",
    ("Uppara", "Sagara"): "",
    ("Vaddera", "Bandi Vaddera"): "",
    ("Vaddera", "Odde"): "",
    ("Vaddera", "Rathi Vaddera"): "",
    ("Vaddera", "Uppu Vaddera"): "",
    ("Velama", "Adi Velama"): "",
    ("Velama", "Koppula Velama"): "",
    ("Velama", "Velama Dora"): "",
    ("Viswabrahmin", "Achari"): "",
    ("Viswabrahmin", "Ausula / Silpi (Sculptor)"): "",
    ("Viswabrahmin", "Kammari (Blacksmith)"): "",
    ("Viswabrahmin", "Kamsali (Gold)"): "",
    ("Viswabrahmin", "Kanchari (Bronze)"): "",
    ("Viswabrahmin", "Vadla / Vadrangi (Carpenter)"): "",
    ("Viswabrahmin", "Viswabrahmana"): "",
    ("Yadava", "Ala Golla"): "",
    ("Yadava", "Golla"): "",
    ("Yadava", "Karna Golla"): "",
    ("Yadava", "Kuruma"): "",
    ("Yadava", "Puja Golla"): "",
    ("Yadava", "Yerra Golla"): "",
}


def telugu_for(caste: str, subcaste: str) -> str:
    """What a card prints for one sub-community of one community.

    The parent is part of the key because three values appear under two parents
    (Koppula Velama, Raju (Any), Velama (Any)); keying on the value alone would
    silently drop one of them, which is the same class of defect as a duplicate
    key. A value we do not carry, or a member's self-described label, comes back
    unchanged: we have no Telugu for it and saying so is better than inventing one.
    """
    values = SUBCASTE_TELUGU.get(caste)
    if values and subcaste in values:
        return values[subcaste]
    for other in SUBCASTE_TELUGU.values():
        if subcaste in other:
            return other[subcaste]
    return subcaste
