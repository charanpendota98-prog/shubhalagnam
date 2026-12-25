"""Telugu names for the sub-community values the catalogue offers.

community_catalog.json -> hindu_subcastes and -> muslim_subcastes are the authority for
which values exist; SUBCASTE_TABLES holds one Telugu table per religion.
This module answers one question for each of them: what does the card print.

A value that maps to its own English text has no acceptable Telugu source yet, and
the card shows the gap instead of a guess. Those rows are deliberate. UNSOURCED is
derived from the map rather than written by hand, so filling one in removes it from
the set by itself.

AN ENGLISH LABEL IS A VISIBLE GAP AND THE ACCEPTABLE FAILURE; A GUESSED NAME IS NOT.
Whoever looks at the unsourced rows next will feel the pressure to fill them. Filling
them by composing the branch onto the parent would make the map look twenty-eight rows
better and the coverage not one member better: a number that improves without a member
seeing anything is false progress. Leave them.

COMPOSED names the rows that are branch plus parent, joined by us. The source
attests the branch word on its own (పాకనాటి, వేలనాడు) and the card needs a single
display string, so the joined form is stored here rather than composed at each
render site, where the three render paths would drift. A composed row is our
construction, not a name any source prints.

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
        "Kanyaka Parameswari": "కన్యకా పరమేశ్వరి",  # the community's own kuladevatha, written in Telugu by the community
        "Komati": "కోమటి",
        "Sadhu Chetty": "సాధు చెట్టి",
        # te.wikipedia ఆర్య వైశ్యులు prints it and calls it the second-largest
        # subdivision of the community:
        # https://te.wikipedia.org/wiki/ఆర్య_వైశ్యులు
        "Trivarnika Vysya": "త్రివర్ణిక వైశ్య",
    },
    "Balija": {
        "Gajula Balija": "గాజుల బలిజ",
        "Lingadhari Balija": "Lingadhari Balija",  # no Telugu source yet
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
        "Niyogi Brahmin (Nandavarika)": "నందవరీక నియోగి",  # composed; te.wikipedia నందవారికులు writes నందవరీక నియోగ బ్రాహ్మణులు
        "Niyogi Brahmin (Prathamasaki)": "ప్రథమశాఖి",
        "Sistla": "Sistla",  # no Telugu source yet
        "Smartha": "స్మార్త",
        "Sri Vaishnava (Iyengar)": "శ్రీ వైష్ణవ",
        "Vaidiki Brahmin (Kasalanadu)": "కాసనాట్లు",  # Auchithyam's primary form; it also prints కోసలనాడు
        "Vaidiki Brahmin (Mulakanadu)": "ములకనాడు వైదిక బ్రాహ్మణ",  # composed: branch + parent, our construction
        "Vaidiki Brahmin (Telaganya)": "తెలగాణ్య వైదిక బ్రాహ్మణ",  # composed: branch + parent, our construction
        "Vaidiki Brahmin (Velanadu)": "వేలనాడు వైదిక బ్రాహ్మణ",  # composed: branch + parent, our construction
        "Vaidiki Brahmin (Venginadu)": "వేంగినాడు వైదిక బ్రాహ్మణ",  # composed: branch + parent, our construction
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
        "Muria": "Muria",  # no Telugu source yet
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
        # Kamma Sangham, a Telugu community association:
        # https://www.kammasangham.in/2025/10/history-of-kamma-or-chowdary.html
        # The page lists the subdivisions as "గంప, ఇల్లువెల్లని, గొడజాతి, కావలి,
        # వడుగ, పెద్ద మరియు బంగారు" and then explains the name in four forms:
        # గొడజాతి, గొడచాటు, గోదా చాటు and గోదాజతి. The form printed here is the one the
        # page uses when it EXPLAINS the name rather than the one in its list, because
        # the explanation is where the author is being careful - the same instinct as
        # taking the operative schedule over a narrative paragraph. A page that uses
        # four spellings is telling us the name is unsettled; the others are recorded
        # so nobody "corrects" this one later.
        "Gampa Kamma": "గంప",
        "Godachati Kamma": "గొడచాటు",  # also గొడజాతి, గోదా చాటు, గోదాజతి
        "Illuvellani Kamma": "ఇల్లువెల్లని",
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
        "Koitur": "Koitur",  # no Telugu source yet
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
        "Sadar": "Sadar",  # no Telugu source yet
        "Veerasaiva Lingayat": "వీరశైవ లింగాయత",
    },
    "Madiga": {
        "Bavuri": "బావురి",
        # no Telugu source yet. The obvious search is a trap: searching for this name
        # returns te.wikipedia మాల దాసరి, which is a sub-caste of Mala - a different
        # community the catalogue tracks separately. That article is not this row's
        # source, and taking it would tell a Madiga member in Telugu that they were Mala.
        "Madiga Dasari": "Madiga Dasari",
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
        # open: sources disagree, English until the owner answers. Evidence for the open
        # question, not a resolution: te.wikipedia రజకుడు prints ధోబీ and then says
        # "కొన్ని ప్రదేశాలలో ధోబా" - some places say Dhoba - so the page is a third voice
        # in the same disagreement. https://te.wikipedia.org/wiki/రజకుడు
        "Dhobi": "Dhobi",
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
        "Gudati Reddy": "గుడాటి రెడ్డి",  # composed: branch + parent, our construction
        "Konda Reddy": "కొండ రెడ్డి",
        "Motati Reddy": "మోటాటి",  # Auchithyam prints both మొటాటి and మోటాటి; greatreddys only మోటాటి
        "Neravati Reddy": "నెరవాటి",  # named-author rule: Auchithyam's form; greatreddys writes నేరేడు, which is also a village
        "Pakanati Reddy": "పాకనాటి రెడ్డి",  # composed: branch + parent, our construction
        "Pedakanti Reddy": "పెడకంటి రెడ్డి",  # composed: branch + parent, our construction
        "Pokanati Reddy": "పోకనాటి రెడ్డి",  # composed: branch + parent, our construction
        "Renati Reddy": "రేనాటి రెడ్డి",  # composed: branch + parent, our construction
        "Velnati Reddy": "వెలనాటి రెడ్డి",  # composed: branch + parent, our construction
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
    "Niyogi Brahmin (Nandavarika)",
    "Vaidiki Brahmin (Kasalanadu)",
    "Vaidiki Brahmin (Mulakanadu)",
    "Vaidiki Brahmin (Telaganya)",
    "Vaidiki Brahmin (Velanadu)",
    "Vaidiki Brahmin (Venginadu)",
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

#: Muslim sub-community values, same shape and same rule as the Hindu table above.
#:
#: SOURCE, AND IT IS ONE STEP REMOVED: the Telugu names below are copied from Telugu
#: Wikipedia's reproduction of the Telangana BC list (G.O.Ms.No.3, 2014), Group B,
#: entries 5, 11 and 13 - https://te.wikipedia.org/wiki/తెలంగాణా_బీసీ_కులాల_జాబితా.
#: That article is a reproduction, not the G.O. itself, so a transcription error in the
#: article would be invisible here. The names are common and the schedule is well
#: reproduced; if the G.O. text itself becomes reachable, cite it and keep the article
#: as the pointer.
#:
#: WHICH FORM WHEN THE PAGE PRINTS TWO: the page carries a numbered schedule and a
#: narrative paragraph, and they disagree in three places - the schedule prints పింజారి,
#: ఖసబ్ and యాబ, the paragraph prints పింజరి, ఖసాబ్ and యాబా. The numbered schedule is
#: the operative list of castes, so it wins here. The variants are recorded so that
#: nobody "corrects" these to the other form later.
#:
#: THIS IS NOT THE RULE USED FOR NOORBASHA, and the difference is the point: there the
#: choice was between two SOURCES (a newspaper headline against the state list) and the
#: named-author source won. Here it is one source disagreeing with itself, and its
#: operative half wins. Two different questions that happen to look alike.
MUSLIM_SUBCASTE_TELUGU: Dict[str, Dict[str, str]] = {
    "Dudekula": {
        "Laddaf": "లద్దాఫ్",
        "Pinjari": "పింజారి",  # paragraph form: పింజరి
    },
    "Qureshi": {
        "Khasab": "ఖసబ్",  # paragraph form: ఖసాబ్
    },
    "Siddi": {
        "Habshi": "హబ్షి",
        "Yaba": "యాబ",  # paragraph form: యాబా
    },
}

#: Both sub-caste tables. Every derivation below walks this tuple, so a table added
#: here is covered by the parity test, the unsourced set and the render path at once.
SUBCASTE_TABLES: Tuple[Dict[str, Dict[str, str]], ...] = (SUBCASTE_TELUGU, MUSLIM_SUBCASTE_TELUGU)

#: Catalogue values that are not community names. Excluded from the map on purpose.
PREFERENCE_LABELS: FrozenSet[str] = frozenset({
    "Adi Andhra (Any)",
    # Muslim roll-ups: the same "(Any)" category rows as the Hindu ones, not names.
    "Dudekula (Any)",
    "Labbai (Any)",
    "Mughal (Any)",
    "Pathan (Any)",
    "Qureshi (Any)",
    "Sheikh (Any)",
    "Siddi (Any)",
    "Syed (Any)",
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
    for table in SUBCASTE_TABLES
    for parent, values in table.items()
    for subcaste, telugu in values.items()
    if telugu == subcaste
)

#: Every value in the map, flattened, for the parity test.
ALL_VALUES: FrozenSet[Tuple[str, str]] = frozenset(
    (parent, subcaste)
    for table in SUBCASTE_TABLES
    for parent, values in table.items()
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
    for table in SUBCASTE_TABLES:
        values = table.get(caste)
        if values and subcaste in values:
            return values[subcaste]
    for table in SUBCASTE_TABLES:
        for other in table.values():
            if subcaste in other:
                return other[subcaste]
    return subcaste
