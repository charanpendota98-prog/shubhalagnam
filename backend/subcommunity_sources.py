"""The register behind the source ids cited beside each name in subcommunity_labels.

Every Telugu row in the map names its source by id, and the id is only worth citing if a
reader of the code can resolve it without opening the delivered table. This file is that
resolution: id -> who published it, when, and the page as it was read on 22 December 2026.

Two tests keep it honest: a row may not cite an id that is missing here, and an id here
may not go uncited. The map is data, so the register is data too.
"""
from __future__ import annotations

from typing import Dict, FrozenSet, Tuple

#: Source id -> (publisher, date and what it is; url).
SOURCES: Dict[str, Tuple[str, str]] = {
    "S1": ("Telangana BC Welfare list (G.O.Ms.No.3, BC Welfare (OP) Dept, 14.08.2014), Telugu", "https://te.wikipedia.org/wiki/తెలంగాణా_బీసీ_కులాల_జాబితా"),
    "S2": ("Andhra Pradesh BC list (140 communities), Telugu", "https://te.wikipedia.org/wiki/ఇతర_వెనుకబడిన_తరగతుల_జాబితా"),
    "S3": ("Samayam Telugu (Times Internet), 12 Sep 2025, on AP dropping the గౌడ్ prefix", "https://telugu.samayam.com/andhra-pradesh/news/andhra-pradesh-government-removing-gowd-word-for-caste-of-ediga-gouda-kalalee-goundla-settibalija-and-srisayana-in-bc-b-category/articleshow/123840787.cms"),
    "S4": ("te.wikipedia, బ్రాహ్మణ", "https://te.wikipedia.org/wiki/బ్రాహ్మణ"),
    "S5": ("te.wikipedia, పద్మశాలి", "https://te.wikipedia.org/wiki/పద్మశాలి"),
    "S6": ("te.wikipedia, గొల్ల", "https://te.wikipedia.org/wiki/గొల్ల"),
    "S7": ("te.wikipedia, జంగం (కులం)", "https://te.wikipedia.org/wiki/జంగం_(కులం)"),
    "S8": ("te.wikipedia, లింగాయతి", "https://te.wikipedia.org/wiki/లింగాయతి"),
    "S9": ("te.wikipedia, కోయ", "https://te.wikipedia.org/wiki/కోయ"),
    "S10": ("ఔచిత్యమ్ (Telugu research monthly), \"ఉమ్మడి నల్లగొండ జిల్లా రెడ్డికులశాఖలు: గోత్రాలు, సంస్కృతి\", Narra Lavender Reddy, July 2024", "https://www.auchithyam.com/2024/jul_2024/full_papers/july24_02.php"),
    "S11": ("GreatReddys, \"యుగయుగాల రెడ్డి వైభవం\"", "https://greatreddys.com/elementor-1295/"),
    "S12": ("te.wikipedia, షెడ్యూల్డ్ కులాల జాబితా (Constitution (SC) Order 1950, Telugu)", "https://te.wikipedia.org/wiki/షెడ్యూల్డ్_కులాల_జాబితా"),
    "S13": ("te.wikipedia, విశ్వబ్రాహ్మణ", "https://te.wikipedia.org/wiki/విశ్వబ్రాహ్మణ"),
    "S14": ("te.wikipedia, ఆర్యవైశ్య", "https://te.wikipedia.org/wiki/ఆర్యవైశ్య"),
    "S15": ("te.wikipedia, తూర్పు కాపు (page exists, body not readable)", "https://te.wikipedia.org/wiki/తూర్పు_కాపు"),
    "S16": ("te.wikipedia, కురుమ", "https://te.wikipedia.org/wiki/కురుమ"),
    "S17": ("the site's own live caste map, frontend/src/lib/telugu-data.ts CASTE_NAMES (a name already shipped at caste level)", ""),
    "S18": ("te.wikipedia, లంబాడి", "https://te.wikipedia.org/wiki/లంబాడి"),
    # The live article is gone as of 23 December 2026 (the title returns nothing); the 2019
    # Kiwix snapshot of Telugu Wikipedia carries it, and that is what the URL points at now.
    "S19": ("te.wikipedia, మాదిగదాసు (2019 Kiwix snapshot; the live page returns nothing)", "http://med.iiab.me/kiwix/wikipedia_te_all_maxi_2019-04/A/%E0%B0%AE%E0%B0%BE%E0%B0%A6%E0%B0%BF%E0%B0%97%E0%B0%A6%E0%B0%BE%E0%B0%B8%E0%B1%81"),
    "S20": ("te.wikipedia, మాల", "https://te.wikipedia.org/wiki/మాల"),
    "S21": ("Janahitham News (Telugu daily), మేరు సంఘం report", "https://janahithamnews.com/kamareddy/sant-namdev-maharaj-676th-death-anniversary"),
    "S22": ("te.wikipedia, చెంచులు", "https://te.wikipedia.org/wiki/చెంచులు"),
    "S23": ("te.wikipedia, యానాదులు", "https://te.wikipedia.org/wiki/యానాదులు"),
    "S24": ("te.wikipedia, ఒడ్డెర", "https://te.wikipedia.org/wiki/ఒడ్డెర"),
    "S25": ("Andhra Pradesh Scheduled Castes list (61 communities), Telugu", "https://te.wikipedia.org/wiki/ఆంధ్రప్రదేశ్_షెడ్యూల్డు_కులాల_జాబితా"),
    "S26": ("Andhra Pradesh Scheduled Tribes list (33 communities), Telugu", "https://te.wikipedia.org/wiki/ఆంధ్రప్రదేశ్_షెడ్యూల్డు_తెగల_జాబితా"),
    "S27": ("BBC News తెలుగు on the Gutti Koya", "https://www.bbc.com/telugu/india-61749679"),
    "S28": ("te.wikipedia, కుమ్మరి (కులం)", "https://te.wikipedia.org/wiki/కుమ్మరి_(కులం)"),
    "S29": ("te.wikipedia, కన్యకా పరమేశ్వరి, and vysyacharity.org (the community writing its own kuladevatha)", "https://te.wikipedia.org/wiki/కన్యకా_పరమేశ్వరి"),
    "S30": ("Andhra Jyothy, Rajaka deity మడివాల (cited by the earlier batch; page not re-fetched here)", ""),
    "S31": ("Andhra Jyothy, 8 Jun 2026, \"కురువలు సంఘటితం కావాలి\": కురువ కార్పొరేషన్, and కురువ and కురుబ named as two social groups", "https://www.andhrajyothy.com/2026/andhra-pradesh/the-kuruvas-need-to-unite-1530617.html"),
    "S32": ("te.wikipedia, యాదవ, section ప్రధాన యాదవ వంశాలు", "https://te.wikipedia.org/wiki/యాదవ"),
    "S33": ("te.wikipedia, బంజారాల చరిత్ర సంస్కృతి", "https://te.wikipedia.org/wiki/బంజారాల_చరిత్ర_సంస్కృతి"),
    "S34": ("te.wikipedia, నందవారికులు", "https://te.wikipedia.org/wiki/నందవారికులు"),
    "S35": ("te.wikipedia, ముద్దరాజు రామన్న (16th-century poet, described as నందవరీక నియోగి బ్రాహ్మణుడు)", "https://te.wikipedia.org/wiki/ముద్దరాజు_రామన్న"),
    "S36": ("Dharshini News, 7 Apr 2024, \"వీరశైవ సమాజంలో మేమూ ఉంటాం\" (లింగ బలిజ సంఘం report)", "https://www.dharshininews.com/25304/"),
    "S37": ("Times Now Telugu, 8 Nov 2023, on the Muria of Bastar", "https://telugu.timesnownews.com/lifestyle/unmarried-men-and-women-of-the-muria-tribe-of-chhattisgarh-live-together-before-marriage-article-105073107"),
    "S38": ("te.wikipedia, గోండు", "https://te.wikipedia.org/wiki/గోండు"),
    "S39": ("Andhra Jyothy, 1 Apr 2025, \"రెల్లి ఉప కులాలకు తీవ్ర అన్యాయం\"", "https://www.andhrajyothy.com/2025/andhra-pradesh/srikakulam/a-grave-injustice-to-the-relli-subcastes-1387991.html"),
    "S40": ("te.wikipedia, బోయ", "https://te.wikipedia.org/wiki/బోయ"),
    "S41": ("సంచిక (Telugu literary magazine), \"కొత్తరాతియుగం: తెలంగాణలో పశుపాలకవ్యవస్థ (కురుమ) సంస్కృతి\", శ్రీ రామోజు హరగోపాల్, 1 Jun 2018", "https://sanchika.com/kottaratiyugam/"),
}

#: Sources that were read and decided something but are cited by no row, with the reason.
#: A source that loses a tiebreak is still evidence: it is why a row reads the way it does.
UNCITED_OK: FrozenSet[str] = frozenset({
    # S11 left this set on 23 December: it is cited now, by రేనాటి రెడ్డి. It was listed
    # here as the named-author rule's losing source, printing నేరేడు where Auchithyam (S10)
    # prints నెరవాటి, and that comparison is still why the Neravati row says నెరవాటి.
    # The నందవారికులు article. It writes the longer నందవరీక నియోగ బ్రాహ్మణులు; the row
    # cites S35, which prints the shorter form the card uses.
    "S34",
})
