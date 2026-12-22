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

COMPOSED names the rows that are branch plus parent, joined by us. The source
attests the branch word on its own (పాకనాటి, వెలనాడు) and the card needs a single
display string, so the joined form is stored here rather than composed at each
render site, where the three render paths would drift. A composed row is our
construction, not a name any source prints, so it is allowed only when all three
of these hold: every part is printed in a Telugu source for that community, the
join uses the relation that source states, and each part is a word a Telugu
reader would use for that community. A join that invents a relation is not a
composition - తెలగాణ్యులు is named among the ఉపశాఖలు but never joined to వైదికి,
so that row stays English. Nor is a join over a machine-translated page, which is
why the Kamma rows stay English.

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
        "Adi Dravida": "ఆది ద్రవిడ",
        "Arundhatiya": "అరుంధతీయ",
        "Arwa Mala": "అరవమాల",  # AP SC list entry 56; the 1950 SC order writes ఆర్వ మాల
        "Relli": "రెల్లి",  # Andhra Jyothy, 1 Apr 2025, "రెల్లి ఉప కులాలకు తీవ్ర అన్యాయం" - the paper names the community in Telugu
    },
    "Are Katika": {
        "Are Katika": "ఆరెకటిక",
        "Suryavamsi Katika": "ఆరె సూర్యవంశి",
    },
    "Arya Vysya": {
        "Arya Vysya": "ఆర్య వైశ్య",
        "Beri Vysya": "బేరి వైశ్య",
        "Kalinga Vysya": "కళింగ వైశ్య",
        "Kanyaka Parameswari": "కన్యకా పరమేశ్వరి",  # the community's own kuladevatha, written in Telugu by the community
        "Komati": "కోమటి",
        "Sadhu Chetty": "సాధు చెట్టి",
        "Trivarnika Vysya": "Trivarnika Vysya",  # no Telugu source yet
    },
    "Balija": {
        "Gajula Balija": "గాజుల బలిజ",
        "Lingadhari Balija": "లింగ బలిజ",  # Telugu news prints the community as లింగ బలిజ (dharshininews.com, 7 Apr 2024); Linga and Lingadhari are one name, Thurston crosses Linga Balija to Lingadari
        "Raju Balija": "Raju Balija",  # no Telugu source yet
        "Sadhu Balija": "Sadhu Balija",  # no Telugu source yet
        "Setti Balija": "శెట్టిబలిజ",
        "Surya Balija": "సూర్యబలిజ",
    },
    "Bestha": {
        "Gangaputra": "గంగపుత్ర",
        "Gundla": "గూండ్ల",
        "Jalari": "జాలరి",
        "Kabbili": "Kabbili",  # no Telugu source yet
    },
    "Bhatraju": {
        "Bhatraju": "భట్రాజు",
    },
    "Bondili": {
        "Bondili Rajput": "బొందిలి రాజపుత్ర",
    },
    "Boya": {
        "Boya": "బోయ",
        "Nayak": "నాయక్",  # te.wikipedia బోయ lists బోయ నాయుడు, బోయ నాయక్ లు among the ఉప కులాలు; the card prints the branch word alone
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
        "Niyogi Brahmin (Nandavarika)": "నందవరీక నియోగి",  # te.wikipedia ముద్దరాజు రామన్న: "అతను నందవరీక నియోగి బ్రాహ్మణుడు" - the card prints the article's own words
        "Niyogi Brahmin (Prathamasaki)": "ప్రథమశాఖి",
        "Sistla": "Sistla",  # no Telugu source yet
        "Smartha": "స్మార్త",
        "Sri Vaishnava (Iyengar)": "శ్రీ వైష్ణవ",
        "Vaidiki Brahmin (Kasalanadu)": "కాసనాట్లు",  # te.wikipedia బ్రాహ్మణ lists కాసనాట్లు among the ఉపశాఖలు; Auchithyam prints the same form
        "Vaidiki Brahmin (Mulakanadu)": "ములకనాడు వైదిక బ్రాహ్మణ",  # composed: te.wikipedia బ్రాహ్మణ has the branch as ములకనాడు/ములకనాట్లు and calls these ఉపశాఖలు of వైదీకీ బ్రాహ్మణులు; the card puts branch first
        "Vaidiki Brahmin (Telaganya)": "Vaidiki Brahmin (Telaganya)",  # still English: te.wikipedia బ్రాహ్మణ names తెలగాణ్యులు among the ఉపశాఖలు but never joins it to వైదికి, so it is a sibling in that list and joining it would assert a relation the source does not
        "Vaidiki Brahmin (Velanadu)": "వెలనాడు వైదిక బ్రాహ్మణ",  # composed: te.wikipedia బ్రాహ్మణ writes "వైదికి వెలనాడు/వెలనాట్లు"; వెలనాడు is the source spelling, వేలనాడు also circulates
        "Vaidiki Brahmin (Venginadu)": "వేంగినాడు వైదిక బ్రాహ్మణ",  # composed: te.wikipedia బ్రాహ్మణ has వేంగినాడు/వేంగినాడ్లు as an ఉపశాఖ; joined to వైదిక బ్రాహ్మణ by us
    },
    "Devanga": {
        "Devanga Chettiar": "దేవాంగ చెట్టియార్",
        "Hatagar": "Hatagar",  # no Telugu source yet
    },
    "Gandla": {
        "Telikula": "తెలికుల",
        "Vaniyan": "Vaniyan",  # no Telugu source yet
    },
    "Gavara": {
        "Gavara": "గవర",
        "Gavara Komati": "గవర కోమటి",
    },
    "Gond": {
        "Muria": "మురియా",  # Telugu news writes మురియా తెగ (Times Now Telugu, 8 Nov 2023)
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
        "Silavanth": "Silavanth",  # no Telugu source yet
        "Veerasaiva Jangam": "వీరశైవ జంగం",
    },
    "Kalinga": {
        "Buragam Kalinga": "బోరగాన కాళింగ",  # AP BC list writes బోరగాన కాళింగ
        "Pandava Kalinga": "Pandava Kalinga",  # no Telugu source yet
    },
    "Kamma": {
        "Chinna Kamma": "చిన్న కమ్మ",
        "Choudary": "చౌదరి",
        "Chowdary": "చౌదరి",
        "Gampa Kamma": "Gampa Kamma",  # still English: the only Telugu list of Kamma subdivisions (kammasangham.in) is a rendering of that page's English, and no other Telugu source carries గంప as a Kamma branch
        "Godachati Kamma": "Godachati Kamma",  # still English: the rendered Kamma list prints గొడజాతి where the English lists print Godachati, and no acceptable source pairs the two spellings
        "Illuvellani Kamma": "Illuvellani Kamma",  # still English: same rendered list as Gampa Kamma; no acceptable Telugu source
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
        "Gutti Koya": "గుత్తికోయ",  # BBC Telugu writes గుత్తికోయలు; the AP ST list writes కొట్టు కోయ
        "Koitur": "కోయ్తూర్",  # te.wikipedia గోండు: గోండులు తమను తాము కోయ్తూర్ అని పిలుస్తారు
        "Raja Koya": "రాచకోయ",
    },
    "Kummara": {
        "Kulala": "కులాల",
        "Kumbhar": "కుమ్మరి",  # AP BC list and te.wikipedia కుమ్మరి (కులం)
        "Salivahana": "శాలివాహన",
    },
    "Kuruba": {
        "Gorrela Kuruba": "గొర్రెల కురుబ",
        "Hattikankana": "Hattikankana",  # no Telugu source yet
        "Kuruva": "కురువ",  # Andhra Jyothy, 8 Jun 2026: కురువ and కురుబ named as two social groups
        "Unnikankana": "Unnikankana",  # no Telugu source yet
    },
    "Lambada": {
        "Banjara": "బంజార",
        "Gor": "గోర్",  # te.wikipedia బంజారాల చరిత్ర సంస్కృతి, section గోర్ బంజారా
        "Lambadi": "లంబాడి",  # one form with the hub name, per the 22 Dec ruling
        "Lambani": "లంబాణి",  # same article: కర్నాటకలో లంబాణి/లంబాణీలు
        "Sugali": "సుగాలి",
    },
    "Lingayat": {
        "Banajiga": "బనజిగ",
        "Panchamasali": "పంచమశాలి",
        "Sadar": "Sadar",  # disputed: every Telugu hit is the Hyderabad Yadava festival సదర్, and ఔచిత్యమ్ (Jul 2024) lists సాదర at number 35 in its 36 Reddy శాఖలు, so this row may be filed under the wrong parent - a catalogue question, not a spelling one
        "Veerasaiva Lingayat": "వీరశైవ లింగాయత",
    },
    "Madiga": {
        "Bavuri": "బావురి",
        "Madiga Dasari": "Madiga Dasari",  # no Telugu source yet
        "Madiga Dasu": "మాదిగదాసు",
        "Mashteen": "మష్తి",
        "Sindhollu": "సిందోళ్ళు",
    },
    "Mala": {
        "Mala Ayawaru": "Mala Ayawaru",  # no Telugu source yet
        "Mala Dasari": "మాలదాసరి",
        "Mala Jangam": "మాల జంగం",
        "Reddi Mala": "రెడ్డి మాల",
        "Sarindla": "Sarindla",  # no Telugu source yet
    },
    "Medari": {
        "Mahendra": "మహేంద్ర",
        "Medari": "మేదరి",
    },
    "Meru": {
        "Meru Darji": "మేరు దర్జీ",
        "Namdev Darji": "Namdev Darji",  # no Telugu source yet
        "Shimpi": "Shimpi",  # no Telugu source yet
    },
    "Mudiraj": {
        "Bant": "Bant",  # no Telugu source yet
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
        "Dhanujaya": "Dhanujaya",  # no Telugu source yet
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
        "Dhobi": "Dhobi",  # open: sources disagree, English until the owner answers
        "Madivala": "మడివాల",  # Andhra Jyothy, the Rajaka deity of that name
    },
    "Raju": {
        "Chandra Vamsam": "చంద్రవంశం",
        "Kshatriya": "క్షత్రియ",
        "Rajulu": "రాజులు",
        "Surya Vamsam": "సూర్యవంశం",
        "Vanniyar Raju": "Vanniyar Raju",  # no Telugu source yet
    },
    "Reddy": {
        "Ayodhyanagar Reddy": "అయోధ్య రెడ్డి",
        "Chitteti Reddy": "చిట్టెపు",  # Auchithyam writes చిట్టెపు; చిట్టేటి circulates with no named source
        "Deshathi Reddy": "దేసట్టి",  # Auchithyam writes దేసట్టి; greatreddys writes దేసటి
        "Ganjam Reddy": "Ganjam Reddy",  # no Telugu source yet
        "Gudati Reddy": "గుడాటి రెడ్డి",  # composed: ఔచిత్యమ్ names గుడాటి one of the శాఖలు of the Reddy కులం ("మోటాటి, గుడాటి, పాకనాటి, పెడకంటి అనే శాఖలు"); రెడ్డి is the community word the same article uses
        "Konda Reddy": "కొండ రెడ్డి",
        "Motati Reddy": "మోటాటి",  # Auchithyam prints both మొటాటి and మోటాటి; greatreddys only మోటాటి
        "Neravati Reddy": "నెరవాటి",  # named-author rule: Auchithyam's form; greatreddys writes నేరేడు, which is also a village
        "Pakanati Reddy": "పాకనాటి రెడ్డి",  # composed: ఔచిత్యమ్ lists పాకనాటి as a శాఖ of the Reddy కులం; రెడ్డి is the community word
        "Pedakanti Reddy": "పెడకంటి రెడ్డి",  # composed: ఔచిత్యమ్ lists పెడకంటి as a శాఖ (its story of the broken axle); some local reports write పడకంటి
        "Pokanati Reddy": "పోకనాటి రెడ్డి",  # composed: ఔచిత్యమ్ names పోకనాటి among the branches derived from the 36 శాఖలు
        "Renati Reddy": "రేనాటి రెడ్డి",  # composed: ఔచిత్యమ్ lists రేనాటి (32) in the 36 శాఖలు; రెడ్డి is the community word
        "Velnati Reddy": "వెలనాటి రెడ్డి",  # composed: ఔచిత్యమ్ writes "వెలనాటి రెడ్లుగా" - the joined form with the plural; the card prints the singular
    },
    "SC Others": {
        "Bindla": "బైండ్ల",  # AP SC list entry 52
        "Chamar": "చమర్",
        "Dandasi": "దండాసి",
        "Samban": "Samban",  # no Telugu source yet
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
        "Penta Telaga": "Penta Telaga",  # no Telugu source yet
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
        "Padma Velama": "Padma Velama",  # still English: te.wikipedia వెలమ prints పద్మనాయక/పద్మనాయకులు, nothing pairs that with the catalogue's "Padma Velama", and పద్మ on its own is not attested for this community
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
        "Ala Golla": "ఆల గొల్ల",  # te.wikipedia యాదవ, ప్రధాన యాదవ వంశాలు
        "Golla": "గొల్ల",
        "Gopala": "Gopala",  # no Telugu source yet
        "Karna Golla": "కర్ణ గొల్ల",
        "Kuruma": "కురుమ",
        "Puja Golla": "పూజ గొల్ల",
        "Yerra Golla": "ఎర్ర గొల్ల",
    },
}

#: Rows that are branch plus parent, joined by us rather than quoted from a source.
COMPOSED: FrozenSet[str] = frozenset({
    "Vaidiki Brahmin (Mulakanadu)",
    "Vaidiki Brahmin (Velanadu)",
    "Vaidiki Brahmin (Venginadu)",
    # Niyogi Brahmin (Nandavarika) and Vaidiki Brahmin (Kasalanadu) were here when this set
    # was written and are not composed: a Telugu source prints each string whole
    # (నందవరీక నియోగి బ్రాహ్మణుడు, కాసనాట్లు), so both are sourced rows.
    # Chitteti, Deshathi, Motati and Neravati were composed when this set was written and
    # are not any more: their values are the branch word on its own (చిట్టెపు, దేసట్టి,
    # మోటాటి, నెరవాటి), each attested in a source, so there is nothing of ours in the
    # string and no reason to hold it back from a share card. They came out rather than
    # stayed in because the category stopped being true of them, not because the risk
    # changed. The Reddy rows still here are the ones where we joined the branch to రెడ్డి.
    "Gudati Reddy",
    "Pakanati Reddy",
    "Pedakanti Reddy",
    "Pokanati Reddy",
    "Renati Reddy",
    "Velnati Reddy",
})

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
