# Sub-community names with no Telugu source: the record of absence

22 December 2026. This note exists so no future lane runs these searches again. It covers the thirty rows that print English.

One of them is not waiting on a search: **Dhobi** is with Cherry, and it prints English until he answers. **Neravati** was decided on the tiebreak below and now prints Telugu.

**An English word on a Telugu card is a visible gap. A wrong Telugu name is an invisible, public statement about who someone is.** That is why the count is thirty and not 0, and it is the first thing to read before filling anything in quickly.

## Why the count is one and not seven

The lane before this one left seven open rows in its state file. A reader who compares that "seven open" against the single question now with Cherry will otherwise conclude five were dropped. They were not.

- **Buragam Kalinga** was settled on the AP BC list, which writes బోరగాన కాళింగ.
- **Gutti Koya** was settled on BBC Telugu, which writes గుత్తికోయలు; the AP ST list carries కొట్టు కోయ, a different branch, so it does not contradict it.
- **Chitteti, Deshathi and Motati** were settled on the named-author rule below: the Telugu research monthly ఔచిత్యమ్ against the community site greatreddys.

All five were applied on 22 December at about 04:15, before this note existed, and each carries its source in the comment beside it in `backend/subcommunity_labels.py`, so the map is where the answer lives rather than a report. **Neravati** was decided later the same morning on the same named-author rule. That leaves **Dhobi**, which is an existence question and not a spelling one: no rule reaches it, and it is the only row with no answer.

**On 23 December that was confirmed by trying to fill it.** The Telugu name of the washerman community is చాకలి, and the catalogue already carries a **Chakali** row beside **Dhobi** under Rajaka, which prints చాకలి from S1. So printing చాకలి on the Dhobi row puts one Telugu name on two catalogue values, and six tests refuse it: the name fingerprint, the source-id fingerprint, the native-read flag, the counts, the frontend parity, and the guard that says two communities may not share a Telugu name unless the sharing is declared. Declaring it would be a decision that Dhobi and Chakali are one community, which is a catalogue change, not a naming one. **So Dhobi is not a search and never was**: either the two rows are one community, or Dhobi is the Hindi word for a community Telugu calls చాకలి, and Cherry's answer decides which.

Seven open became five decided and two open, then six decided and one open. Nothing was dropped and nothing was asked twice.

## Second pass, the evening of 22 December: three more sourced, and the Kamma list re-examined

Each of the 31 was searched as its own question rather than as one sweep, in English and then in Telugu script. Three rows came back with a Telugu name from an acceptable source and are now in the map:

- **Lingadhari Balija -> లింగ బలిజ.** Dharshini News, 7 April 2024, a report on the లింగ బలిజ సంఘం: "లింగ బలిజ కులస్తుల అభివృద్ధి కోసమే సంఘంను ఏర్పాటు". The paper names the community in Telugu prose; Linga and Lingadhari are one name, which Thurston crosses ("Linga Balija ... Lingadari").
- **Muria -> మురియా.** Times Now Telugu, 8 November 2023, writes మురియా తెగ about the Muria of Bastar. A Telugu newsroom's own rendering, not ours.
- **Koitur -> కోయ్తూర్.** Telugu Wikipedia, గోండు: "గోండులు తమను తాము కోయ్తూర్ అని పిలుస్తారు" - the name the Gonds use for themselves, printed in Telugu.

**Gampa Kamma and Illuvellani Kamma were tested against kammasangham.in and left in English.** That page does carry a Telugu list of the Kamma subdivisions (గంప, ఇల్లువెల్లని, గొడజాతి, కావలి, వడుగ, పెద్ద, బంగారు), and it is the only such list found. But its Telugu is a rendering of its own English: the same paragraphs translate "captains" as కెప్టెన్లను and reproduce the English subdivision list word for word, which is the excluded kind in the section below. The earlier lane's exclusion of this site holds up on re-reading. Godachati Kamma stays English for the same reason, with one more: that list writes గొడజాతి where the English lists write Godachati, and no source pairs the two spellings.

## What was searched, for every one of them

- Telangana BC Welfare list, Telugu
- Andhra Pradesh BC list, Telugu
- Andhra Pradesh Scheduled Castes list, Telugu
- Andhra Pradesh Scheduled Tribes list, Telugu
- the Telugu Wikipedia article for each name's parent community (బలిజ, కమ్మ, రెడ్డి, కురుబ, లంబాడి, గొల్ల, మాల, మాదిగ, ముదిరాజ్, విశ్వబ్రాహ్మణ, తెలగ, కాపు, ఉప్పర, దేవాంగ, మేరు, బ్రాహ్మణ and the rest)
- Telugu news, searched in Telugu script rather than in English
- a Telugu research monthly and community-association sites, where one existed for the community (the register's S10, S11 and S29 are of this kind)

The register these seven kinds come from is the S1 to S34 list in the sourced table delivered with this work, which is the record of what the previous lane and this one actually opened, not a summary of it. Every source kind in that register appears above; nothing was searched that is not on this list.

None of them prints these words as a community name. Where a hit existed it was one of the excluded kinds below.

## The thirty

**This note does not list them, on purpose.** The map is the list - every row whose printed value equals its catalogue value - and the count is pinned by `test_the_counts_are_the_ones_the_register_records` in `backend/test_subcommunity_labels.py`. An enumerated copy here drifted from the map twice on 22 December, which is exactly the failure the rest of this work exists to stop.

**They are not one backlog.** Eight read as not-Telugu on a Telugu card and twenty-one read as Telugu written in Latin script, and those are different severities. The twenty-one look unfinished rather than wrong: a Telugu speaker recognises the word and sees it in the wrong script, and nobody is misnamed by it. The eight are a language question, not a script one.

They fall into three groups, and only one of them is a gap:

- **Five whose name belongs to another language** (`NOT_TELUGU` in the map): Hatagar, Vaniyan, Vanniyar Raju, Namdev Darji, Shimpi. English is the correct form for those; a Telugu spelling would be our transliteration.
- **One whose language is unestablished**: Silavanth. Thurston's Sīlavant, and nothing shows whether Telugu speakers use it. It prints English, and it is deliberately not in `NOT_TELUGU`, because that set claims the other language is established and this row only claims we have not verified it.
- **Three that were composed from a branch word and a community word and are still English**: Vaidiki Brahmin (Mulakanadu), Vaidiki Brahmin (Venginadu) and Pokanati Reddy, none of which any source prints joined (see the section below).
- **Twenty-one Telugu communities with no Telugu form found.** Seven of those are with Cherry (the six on the review list - Godachati Kamma, Madiga Dasari, Sadar, Sistla, Vaidiki Brahmin (Telaganya), Padma Velama - plus Dhobi), and fourteen have not been asked of anyone: Bant, Dhanujaya, Gampa Kamma, Ganjam Reddy, Gopala, Illuvellani Kamma, Kabbili, Mala Ayawaru, Pandava Kalinga, Penta Telaga, Raju Balija, Sadhu Balija, Samban, Sarindla.

Four of the twenty-one are disputed rather than merely unfound, and the reason is beside each in the map: **Godachati Kamma** (a rendered list offers గొడజాతి in the position the English lists give Godachati, and nothing pairs the spellings), **Madiga Dasari** (Telugu papers write మాదిగ, దాసరి as two communities in one organisation's name, never the compound), **Sadar** (every Telugu hit is the Hyderabad Yadava festival సదర్, and S10 lists సాదర at number 35 among its 36 Reddy శాఖలు, so the row may be under the wrong parent - that is a catalogue question with a member-visible consequence and it is recorded here as a finding rather than fixed), **Sistla** (a house name: the Telugu for it is the surname itself, and only name-meaning sites print it).

## Nine rows left this list on 23 December

**Trivarnika Vysya** now prints త్రివర్ణిక వైశ్య from S14, the te.wikipedia ఆర్యవైశ్య article. It carries the community as its own section heading, and its population sentence calls them త్రివర్ణిక వైశ్యులు, so this is a name the source prints rather than one we built. It was already in the register for the neighbouring Arya Vysya rows; what was missing was the reading, not the source.

**Hattikankana and Unnikankana** now print హత్తికంకణ and ఉన్నికంకణ from S41, సంచిక, 1 June 2018, "కొత్తరాతియుగం: తెలంగాణలో పశుపాలకవ్యవస్థ (కురుమ) సంస్కృతి" by శ్రీ రామోజు హరగోపాల్. It says the కురుమ/కురుబ community is divided into four ఉపకులాలు and prints "హత్తికంకణ కురుమ, ఉన్నికంకణ కురుమ" as the first two. Both rows leave `NOT_TELUGU`, the way Koitur and Muria left it: not by a decision, but because a Telugu source prints the Telugu form. The card prints the branch word alone, as the Nayak row does, and the comment beside each row quotes the phrase the article prints.

**Five Reddy branches** now print గుడాటి రెడ్డి, పాకనాటి రెడ్డి, పెడకంటి రెడ్డి, వెలనాటి రెడ్డి and రేనాటి రెడ్డి, four of them from S10's prose and one from S11's group heading, after the article was read in full rather than skimmed for its branch list. పోకనాటి stays English because neither source joins it to రెడ్డి.

That is the shape of the remaining rows: not a search nobody has run, but a source already in the register that a lane has not read closely enough. Anyone reopening this note should start from the register, not from the web.

## The nine that went back to English, and the one that came back

On 23 December the map briefly printed nine joined names: six Reddy branches (Gudati, Pakanati, Pedakanti, Pokanati, Renati, Velnati) and three Vaidiki Brahmin branches (Mulakanadu, Velanadu, Venginadu). Each was the branch word plus the community word, and each part had a source: the branch words and రెడ్డి from S10 (ఔచిత్యమ్, July 2024), the branch words and బ్రాహ్మణ from S4 (te.wikipedia, బ్రాహ్మణ).

They are English again, and the rule that took them back is the rule for every future row: **two sourced words joined by us is still a name we made up.** A member does not ask whether the words are real, they ask whether that is what their community is called, and only a source printing the whole name answers that. **That last sentence was wrong for five of the six Reddy branches, and it was found out on 23 December by reading S10 in full rather than reading its word list.** The earlier lane checked that the article prints each branch word; it never checked whether it prints the branch joined to రెడ్డి. It does, as its own section headings - "(ఐ) గుడాటి రెడ్లు", "(ఏ) పాకనాటి రెడ్లు", "(ఎ) పెడకంటి రెడ్లు" - and in prose: "గుడాటి రెడ్డి శాఖ వారు నకిరేకల్, తుంగతుర్తి...", "పెడకంటి రెడ్డి శాఖకు చెందుతుంది", "కొందరు వెళ్లి వెలనాటి రెడ్లుగా". S11 prints "పాకనాటి, వెలనాటి, రేనాటి రెడ్లు". పోకనాటి has no joined form in either source.

**All five print Telugu now, on the singular the prose uses, and పోకనాటి stays English.** Gudati, Pakanati and Pedakanti cite S10's prose and its heading form is quoted beside them, Velnati cites the phrase that names it joined to రెడ్లు, and Renati cites S11's group heading. పోకనాటి's comment says what was actually established: it appears only among bare branch names, and neither source joins it to రెడ్డి. The lesson is not that the revert was wrong; it is that "no source prints it" is a claim about a search that has to be described before anyone relies on it, and this one was a claim about a word list that nobody had read past.

**Velanadu came back on its own source, later the same day.** S4, the బ్రాహ్మణ article, divides వైదీకీ బ్రాహ్మణులు into "వైదికి వెలనాడు/వెలనాట్లు, వేంగినాడు/వేంగినాడ్లు, ములకనాడు/ములకనాట్లు, కోసలనాడు/కోసలనాట్లు తదితర బ్రాహ్మణులు". వైదికి వెలనాడు is the article's own joined form, so that row prints it and cites S4. Mulakanadu and Venginadu appear in the same sentence only as bare branch words, and joining those would be our construction, so they stay English. One sentence, one row in and two rows out.

Nothing is lost: the joined form and its source id sit in a comment beside each of the nine rows in `backend/subcommunity_labels.py`, so a future lane can see exactly what was tried rather than trying it again. The `COMPOSED` mechanism itself is gone, from the map, the test and the frontend, so the rule is structural rather than a set somebody could re-populate: there is no longer a way to print a joined name even by mistake. If a source ever prints one of these nine as a name, the row moves to Telugu with that source cited and the comment goes away.


## The outcome: the thirty stay English, and that is the decision

Written on 23 December 2026 so nobody reopens this as unfinished work. **Thirty rows print English and that is where this lane stops.** 162 of 192 carry a Telugu name from a source that prints it, and the other thirty carry none because no acceptable source prints one.

Why it stops here rather than continuing: Cherry's rule is everyday Telugu, and a sub-community name that nobody can source is not everyday Telugu. It would be a guess with a citation-shaped hole beside it, and a wrong community name is an invisible public statement about who somebody is while an English word is a visible gap. The lane also spent all three source kinds it had - the register on 23 December, the newspaper route on 23 December, and the government route earlier, with the Telangana survey published in English only. The one route left, a community association's own site, is deliberately not used: an association naming itself is not evidence about what a community calls itself, and it is where a wrong answer would arrive dressed as a sourced one.

**So the remaining thirty are a finished state, not a queue.** Five are names from another language and English is correct. Dhobi is one community or two and only Cherry can say which. Sistla is a family name and Silavanth has no established language. Three are composed rows no source prints joined. Twenty-one have no Telugu form in any source we can use. None of those is waiting on work; each is waiting on a source that does not exist yet, or on a decision nobody has made.

## What evidence would change the answer

Not another search. These, specifically:

1. **The G.O. itself, not Wikipedia's transcription of it.**  The four state lists above are Telugu Wikipedia pages reproducing the government list. An amended G.O., or a list that enumerates sub-groups where the page gives only the parent, is a new fact rather than a new search.
2. **The 2024 Telangana Caste Survey's group list published in Telugu.** The visualisations of it keep the census's English group labels. If the state publishes the Telugu enumeration, names like Mala Ayawaru and Sarindla may appear in it as the state writes them. **Checked on 22 December: that edition does not exist.** Volume IV (des.telangana.gov.in, SEEEPC Volume-04.pdf) is published in English throughout - the extracted text carries no Telugu characters at all - and it lists Mala Ayawaru, Samban and Relli as English labels. So the highest-tier route to a Telugu spelling for those rows is closed until the state publishes a Telugu edition, and nobody needs to run that search again. A Telugu-language visualisation of the same survey (tgdatahub.com/seeepc/te, checked 23 December) keeps the census's English group labels inside its Telugu pages - "Madiga Dasu, Mashteen కుల డేటా" - and its surrounding Telugu reads as machine translation, so it carries no Telugu form for those rows either.
3. **A community association publishing its own sub-division names in Telugu**, not in English and not machine-translated. Two Balija rows remain and both Kamma rows are the likeliest: those communities have sangams with websites. The test is whether the Telugu reads as written or as rendered, which is how kammasangham.in was excluded twice, and it is the test that the Lingadhari row passed on a Telugu newspaper instead.
4. **A Telugu newspaper feature on that specific community**, a profile piece or a sangam meeting report. That is exactly how కురువ was sourced on 22 December: Andhra Jyothy, 8 June 2026, which names కురువ and కురుబ as two social groups. Local-page reporting names small communities in Telugu where no list does.
5. **For the five whose name belongs to another language** (Hatagar, Vaniyan, Vanniyar Raju, Namdev Darji, Shimpi): a source that prints the name in Telugu script, whatever language the page is written in. A Kannada or Tamil page that prints only its own script does not qualify, because the Telugu would then be our transliteration. The decision on that rule was taken on 23 December; what is left is the search. Koitur and Muria left this group the honest way: not by a decision, but because a Telugu source prints the Telugu form. **Silavanth** is a separate case: neither its language nor its local spelling is established, so it prints English without being counted as another-language name. **Sadar and Bant** were in this group when it was written and do not belong here: both are Telugu communities, listed above as unsourced.

## What does not count, and was already tried

A machine translation of an English article; a script converter run over the English spelling; a blog with no named author; a name built from the English spelling; an English colonial ethnography (Thurston) that gives the word but not in Telugu. Those are the sources that exist for most of the 30, and they are why the rows are empty.

## The register is exhausted for the twenty-one, checked 23 December 2026

The twenty-one rows with no Telugu form found were read against the register again on 23 December, source by source rather than by searching the web, because the register is where a name already paid for would be. It gave nothing, and the sources tried are these, so the next lane starts from the list rather than from the beginning:

- **S20, te.wikipedia మాల** is an 842-character stub and carries no sub-group names, so Mala Ayawaru and Sarindla get nothing from it.
- **S25, the AP Scheduled Castes list**, and **S12, the SC order list**, enumerate communities without sub-groups; Samban, Mala Ayawaru and Sarindla appear only as English labels or not at all.
- **S19, te.wikipedia మాదిగదాసు**, now points at the 2019 snapshot because the live page is gone, and it names the community only in its title.
- **S32, te.wikipedia యాదవ**, has no గోపాల; **S7, జంగం**, has no సిలవంత్; **S13, విశ్వబ్రాహ్మణ**, and **S36, Dharshini News**, carry no బలిజ sub-divisions.
- **S4, te.wikipedia బ్రాహ్మణ**, names తెలగాణ్యులు and the నాడు branch words but joins none of them, which is why Telaganya, Mulakanadu and Venginadu stay English.
- **S10, ఔచిత్యమ్**, lists పోకనాటి among bare branch names and never joins it to రెడ్డి.

**What that closes and what it does not.** The register is closed for these rows: every entry that covers their parent community has been read, and none of them prints the name. What remains open is not the register but two kinds of source the lane has not read - a community association publishing its own sub-division names in Telugu (route 3 below), and a Telugu newspaper feature on one of these communities (route 4). Those are new evidence, not a second pass over what we have, and nobody should re-read the register looking for them.

### The newspaper route, tried on 23 December

The other untried route was a Telugu newspaper feature naming one of these communities. Eleven names were searched in Telugu script across the Telugu news domains - Andhra Jyothy, Eenadu, Sakshi, Namasthe Telangana, Suryaa, Andhra Prabha, V6 Velugu, Samayam and Andhra Bhoomi: రాజు బలిజ, సాధు బలిజ, పెంట తెలగ, గంజాం రెడ్డి, పాండవ కళింగ, బంటు, ధనుంజయ, కబ్బిలి, ఇల్లువెల్లని, మాల అయవారు and గొడచాటి.

What came back was not the communities. బంటు and ధనుంజయ return people's names (బంటు వెంకటేశ్వర్లు, ధనుంజయరెడ్డి); కబ్బిలి returns కపిలి folk material and a dictionary story; పెంట తెలగ returns తెలగ కులస్థులు, the parent community, and a festival at a place called Penta; గంజాం returns the Odisha district; పాండవ కళింగ and గొడచాటి return temple and jatara pieces that share the words and not the community; మాల అయవారు returns మాల coverage without the sub-group; రాజు బలిజ and సాధు బలిజ return Balija coverage that names neither.

So the route is tried and empty for these eleven, and that is a statement about this date and these domains rather than a law: a paper can publish a feature tomorrow. Nobody should re-run these eleven, and anyone who does run the route should pick a name not on this list.

## The tiebreak, when no state list carries the name

**Where no state list carries the name, the named-author source wins.** The state lists are the first authority wherever they have anything to say: two names in one entry are one community, two entries are two communities. When they say nothing about a name, the source with a named author and an editorial standard decides it, ahead of a community association site. That is the rule that decided Chitteti (చిట్టెపు), Deshathi (దేసట్టి), Motati (మోటాటి) and Neravati (నెరవాటి): the Telugu research monthly ఔచిత్యమ్ in each case, against the community site greatreddys. It is written down here so the next six are not decided by whoever happens to be on shift.

## The rule for the next lane

Fill a row only from evidence of kinds 1 to 4 above. If the only hit is one of the excluded kinds, leave the row printing English and add what you checked to this note. Do not move the count for its own sake: every row here is one a member will read as their own name.

The sourced table and the register behind it are `sourced-table.md`, delivered with this work; the code that prints the labels is `backend/subcommunity_labels.py` and `frontend/src/lib/subcommunity-labels.ts`, and the parity test between them is what keeps the two honest.
