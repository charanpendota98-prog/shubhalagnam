"use client";

import { paginate, CASTES_PAGE_SIZE } from "@/lib/pagination";
import PaginationNav from "@/components/PaginationNav";
import "@/components/community-workspace.css";

/**
 * 👑 CASTES DIRECTORY — మన వివాహ 2.0 (Ultra-Neat & Best-in-Class UI)
 * ====================================================================
 * Selected Telugu Community Hubs (not an exhaustive official classification):
 *   • Pure Telugu + English Bilingual Community Cards
 *   • Dedicated Bride & Groom Direct Action Portals
 *   • Only listed links or explicitly configured support contacts; no guessed fallback links
 *   • Category Filters (OC, BC, SC, ST, All) & Realtime In-Search
 *   • Zero Awkward Wrapping or Layout Cuts
 */
import { useState, useMemo, Fragment } from "react";
import Link from "@/components/LocaleLink";
import Reveal from "@/components/Reveal";
import SectionHeading from "@/components/SectionHeading";
import { ALL_CHANNELS, CHANNEL_STATS } from "@/lib/channels";
import { resolveChannelLinks, useChannelDirectoryLinks } from "@/lib/channel-links";
import { TelegramIcon, WhatsAppIcon } from "@/components/BrandIcons";
import { useLang } from "@/lib/lang";
import { CASTE_SUBCASTES, CASTE_TELUGU, CASTES_DETAILED, OTHER_COMMUNITY_OPTION, REGISTRATION_COMMUNITIES, RELIGION_TELUGU, genericCommunityRank } from "@/lib/telugu-data";
import { CASTES, buildSlug, type CasteInfo } from "@/lib/seo-pages";

type CommunityCategory = "OC" | "BC" | "SC" | "ST" | "OTHER";
type CommunityCategoryFilter = "ALL" | CommunityCategory;
type DirectoryMode = "HUBS" | "REGISTRATION";
type DirectoryLayout = "GRID" | "COMPACT";

type DirectoryTab<K extends string> = { key: K; en: string; te: string };

const CATEGORY_TABS: DirectoryTab<CommunityCategoryFilter>[] = [
  { key: "ALL", en: "All communities", te: "అన్ని సమాజాలు" },
  { key: "OC", en: "OC", te: "OC" },
  { key: "BC", en: "BC", te: "BC" },
  { key: "SC", en: "SC", te: "SC" },
  { key: "ST", en: "ST", te: "ST" },
  { key: "OTHER", en: "Other", te: "ఇతర" },
];

const LINK_TABS: DirectoryTab<"ALL" | "TELEGRAM" | "WHATSAPP">[] = [
  { key: "ALL", en: "Any listed link", te: "ఏదైనా లిస్టు చేసిన లింక్" },
  { key: "TELEGRAM", en: "Telegram listed", te: "Telegram లింక్ ఉంది" },
  { key: "WHATSAPP", en: "WhatsApp channel listed", te: "WhatsApp ఛానల్ లింక్ ఉంది" },
];

type ReligionFilter = "ALL" | "Hindu" | "Muslim" | "Christian";

const RELIGION_TABS: DirectoryTab<ReligionFilter>[] = [
  { key: "ALL", en: "All religions", te: "అన్ని మతాలు" },
  { key: "Hindu", en: "Hindu", te: "హిందూ" },
  { key: "Muslim", en: "Muslim", te: "ముస్లిం" },
  { key: "Christian", en: "Christian", te: "క్రైస్తవ" },
];

/**
 * The second axis. Religion and reserve category are different questions, and a chip
 * row that mixed them would read as though SC were a faith - so this is its own row,
 * under its own heading, and it filters on CasteInfo.group rather than religion.
 * Only SC and ST are here because only they are filed under a bucket: every OC and BC
 * community is in the alphabetical list under its own name.
 */
type GroupFilter = "ALL" | "SC" | "ST";
const GROUP_TABS: DirectoryTab<GroupFilter>[] = [
  { key: "ALL", en: "All", te: "అన్నీ" },
  { key: "SC", en: "SC", te: "ఎస్సీ" },
  { key: "ST", en: "ST", te: "ఎస్టీ" },
];

type CasteDisplayCard = {
  key: string;
  teluguName: string;
  englishName: string;
  category: CommunityCategory;
  subcastes: string[];
  matchQuery: string;
  route: CasteInfo;
};

type CommunityMetadata = {
  englishName: string;
  teluguName: string;
  category: CommunityCategory;
  casteLookup?: string;
  matchQuery?: string;
};

// Presentation labels supplement the canonical channel registry. All route
// slugs and external destinations below are derived from that registry.
const COMMUNITY_METADATA: Record<string, CommunityMetadata> = {
  reddy: { englishName: "Reddy", teluguName: "రెడ్డి", category: "OC", casteLookup: "Reddy", matchQuery: "Reddy" },
  kamma: { englishName: "Kamma", teluguName: "కమ్మ", category: "OC", casteLookup: "Kamma", matchQuery: "Kamma" },
  kapu: { englishName: "Kapu / Balija / Telaga", teluguName: "కాపు / బలిజ / తెలగ", category: "OC", casteLookup: "Kapu", matchQuery: "Kapu, Balija, Telaga" },
  velama: { englishName: "Velama", teluguName: "వెలమ", category: "OC", casteLookup: "Velama", matchQuery: "Velama" },
  brahmin: { englishName: "Brahmin", teluguName: "బ్రాహ్మణ", category: "OC", casteLookup: "Brahmin", matchQuery: "Brahmin" },
  vysya: { englishName: "Arya Vysya / Komati", teluguName: "ఆర్య వైశ్య / కోమటి", category: "OC", casteLookup: "Arya Vysya", matchQuery: "Vysya, Komati" },
  raju_kshatriya: { englishName: "Raju / Kshatriya", teluguName: "రాజు / క్షత్రియ", category: "OC", casteLookup: "Raju", matchQuery: "Raju, Kshatriya" },
  yadava_goud: { englishName: "Yadava / Golla", teluguName: "యాదవ / గొల్ల", category: "BC", casteLookup: "Yadava", matchQuery: "Yadava, Golla" },
  goud: { englishName: "Goud / Ediga", teluguName: "గౌడ్ / ఈడిగ", category: "BC", casteLookup: "Goud", matchQuery: "Goud, Ediga" },
  padmashali_weavers: { englishName: "Padmashali / Devanga", teluguName: "పద్మశాలి / దేవాంగ", category: "BC", casteLookup: "Padmashali", matchQuery: "Padmashali, Padmasali, Devanga" },
  viswabrahmana: { englishName: "Viswabrahmin / Viswakarma", teluguName: "విశ్వబ్రాహ్మణ / విశ్వకర్మ", category: "BC", casteLookup: "Viswabrahmin", matchQuery: "Viswabrahmana, Viswabrahmin, Viswakarma" },
  munnuru_kapu: { englishName: "Munnuru Kapu", teluguName: "మున్నూరు కాపు", category: "BC", casteLookup: "Munnuru Kapu", matchQuery: "Munnuru Kapu, Munnuru" },
  mudiraj: { englishName: "Mudiraj / Tenugollu", teluguName: "ముదిరాజ్ / తెనుగొల్లు", category: "BC", casteLookup: "Mudiraj", matchQuery: "Mudiraj, Tenugollu" },
  kuruma: { englishName: "Kuruma", teluguName: "కురుమ", category: "BC", matchQuery: "Kuruma" },
  rajaka: { englishName: "Rajaka / Chakali", teluguName: "రజక / చాకలి", category: "BC", casteLookup: "Rajaka", matchQuery: "Rajaka, Chakali" },
  kummari: { englishName: "Kummari / Kummara", teluguName: "కుమ్మరి", category: "BC", casteLookup: "Kummara", matchQuery: "Kummari, Kummara" },
  perika: { englishName: "Perika", teluguName: "పెరిక", category: "BC", casteLookup: "Perika", matchQuery: "Perika" },
  others_bc: { englishName: "Other BC Communities", teluguName: "ఇతర BC సమాజాలు", category: "BC", matchQuery: "" },
  mala: { englishName: "Mala", teluguName: "మాల", category: "SC", casteLookup: "Mala", matchQuery: "Mala" },
  madiga: { englishName: "Madiga", teluguName: "మాదిగ", category: "SC", casteLookup: "Madiga", matchQuery: "Madiga" },
  others_sc: { englishName: "Other SC Communities", teluguName: "ఇతర SC సమాజాలు", category: "SC", casteLookup: "SC Others", matchQuery: "" },
  lambada_banjara: { englishName: "Lambada / Banjara", teluguName: "లంబాడి / బంజారా", category: "ST", casteLookup: "Lambada", matchQuery: "Lambada, Banjara, Sugali" },
};

/* Hubs whose channel serves MORE THAN ONE name, and so had no Telugu heading.
 *
 * Why they are paired: the heading is a CHANNEL title, not a taxonomy. seo-pages.ts
 * derives it from the channel name ("Boya • Valmiki Brides" -> "Boya • Valmiki"), so a
 * hub is paired when one channel serves both names - and the pairings are not all the
 * same kind. Boya and Valmiki, and Jangam and Lingayat, are separate communities that
 * this site lists separately in CASTES_DETAILED: the bullet joins two communities.
 * Bestha with Gangaputra, and Gandla with Telikula, are a community with one of its own
 * subcastes (telugu-data.ts: Bestha's subcastes include Gangaputra, Gandla's include
 * Telikula). A heading therefore cannot name a category, and must not assert that two
 * names are one community: it writes the names the channel already writes.
 *
 * The Telugu for those names was never missing from the site. It is in the channel's own
 * bilingual description - "బోయ • వాల్మీకి - Boya • Valmiki (Brides). Sub-castes: ..." -
 * which this same page renders on the channel row below the heading that had no Telugu.
 * The fallback reads it from there instead of inventing spellings here, which also covers
 * hubs added later. No equivalence is claimed; membership and pagination are untouched.
 *
 * PROVISIONAL, for the user's native check rather than settled here: జంగం • లింగాయత is the
 * channel's spelling and sits next to లింగాయత్ in telugu-data.ts. Both are existing site
 * spellings; which one is right is his to say. */
const TELUGU_SCRIPT = /[\u0C00-\u0C7F]/;

/** The Telugu half of a channel's bilingual description, when it has one. */
function teluguNameFromChannelDescription(description?: string): string {
  const head = (description || "").split("—")[0].trim();
  return TELUGU_SCRIPT.test(head) ? head : "";
}

/** Build every public hub from canonical channel-backed caste routes. */
const EXTENDED_COMMUNITIES: CasteDisplayCard[] = CASTES.map((route) => {
  const metadata = COMMUNITY_METADATA[route.key];
  const englishName = metadata?.englishName || route.name;
  const casteLookup = metadata?.casteLookup || englishName;
  return {
    key: route.key,
    route,
    englishName,
    teluguName: metadata?.teluguName || teluguNameFromChannelDescription(route.desc) || CASTE_TELUGU[casteLookup] || route.name,
    category: metadata?.category || "OTHER",
    subcastes: CASTE_SUBCASTES[casteLookup] || [],
    matchQuery: metadata?.matchQuery ?? englishName,
  };
}).sort((a, b) => a.englishName.localeCompare(b.englishName, "en", { sensitivity: "base" }));

/** Match a registration label to a hub only when a configured search alias,
 * registration parent, or listed sub-community explicitly connects them. */
function hubForRegistrationOption(englishName: string): CasteDisplayCard | undefined {
  const normalizedName = englishName.trim().toLocaleLowerCase("en").replace(/\s+/g, " ");
  return EXTENDED_COMMUNITIES.find((hub) => {
    const metadata = COMMUNITY_METADATA[hub.key];
    const labels = [
      metadata?.englishName,
      metadata?.casteLookup,
      ...(metadata?.matchQuery || "").split(","),
      ...hub.subcastes,
    ];
    return labels.some((label) => label?.trim().toLocaleLowerCase("en").replace(/\s+/g, " ") === normalizedName);
  });
}

type ChannelLinkState = ReturnType<typeof useChannelDirectoryLinks>;
const NO_CHANNEL_LINKS = { telegram: "", whatsapp: "", whatsappIsDirect: false } as const;

function channelLinks(key: string | undefined, directory: ChannelLinkState) {
  if (!key) return NO_CHANNEL_LINKS;
  const channel = ALL_CHANNELS.find((item) => item.key === key);
  return channel ? resolveChannelLinks(channel, directory) : NO_CHANNEL_LINKS;
}

export default function CastesClient({ page = 1 }: { page?: number }) {
  const { lang } = useLang();
  const te = lang === "te";
  const channelDirectory = useChannelDirectoryLinks();
  const getChannelLinks = (key?: string) => channelLinks(key, channelDirectory);
  const [search, setSearch] = useState("");
  const [directoryMode, setDirectoryMode] = useState<DirectoryMode>("HUBS");
  const [layout, setLayout] = useState<DirectoryLayout>("GRID");
  const [selectedLetter, setSelectedLetter] = useState("ALL");
  const [selectedCat, setSelectedCat] = useState<CommunityCategoryFilter>("ALL");
  const [selectedLink, setSelectedLink] = useState<"ALL" | "TELEGRAM" | "WHATSAPP">("ALL");
  const [selectedReligion, setSelectedReligion] = useState<ReligionFilter>("ALL");
  const [selectedGroup, setSelectedGroup] = useState<GroupFilter>("ALL");
  /* The registration list is a view you switch to, not an indexed page, so it
     pages in place: every entry stays reachable without inventing URLs. */
  const [regPage, setRegPage] = useState(1);

  const filteredCastes = useMemo(() => {
    const q = search.trim().toLowerCase();
    return EXTENDED_COMMUNITIES.filter((c) => {
      const matchesQuery = !q || [c.englishName, c.teluguName, c.route.name, ...c.subcastes]
        .some((value) => value.toLowerCase().includes(q));
      const matchesCat = selectedCat === "ALL" || c.category === selectedCat;
      const matchesLetter = selectedLetter === "ALL" || c.englishName.trim().charAt(0).toUpperCase() === selectedLetter;
      const links = [channelLinks(c.route.bride?.key, channelDirectory), channelLinks(c.route.groom?.key, channelDirectory)];
      const matchesLink = selectedLink === "ALL"
        || (selectedLink === "TELEGRAM" && links.some((link) => Boolean(link.telegram)))
        || (selectedLink === "WHATSAPP" && links.some((link) => Boolean(link.whatsapp)));
      return matchesQuery && matchesCat && matchesLink && matchesLetter;
    });
  }, [search, selectedCat, selectedLink, selectedLetter, channelDirectory]);

  const filteredRegistrationOptions = useMemo(() => {
    const q = search.trim().toLowerCase();
    const matches = REGISTRATION_COMMUNITIES.filter((community) => {
      const matchesQuery = !q || [community.en, community.te, community.display, ...community.subcastes]
        .some((value) => value.toLowerCase().includes(q));
      const matchesLetter = selectedLetter === "ALL" || community.en.trim().charAt(0).toUpperCase() === selectedLetter;
      // Religion is a first-class filter: a Muslim or Christian member must be able to
      // reach their own communities without scrolling past 38 Hindu ones.
      const matchesReligion = selectedReligion === "ALL" || community.religion === selectedReligion;
      const matchesGroup = selectedGroup === "ALL" || community.group === selectedGroup;
      return matchesQuery && matchesLetter && matchesReligion && matchesGroup;
    });
    // Generic entries ("Caste No Bar", "Other Muslim", "Other / self-described")
    // close the list in every view, never open it.
    const ordered = [
      ...matches.filter((community) => genericCommunityRank(community.en) === -1),
      ...matches
        .filter((community) => genericCommunityRank(community.en) !== -1)
        .sort((a, b) => genericCommunityRank(a.en) - genericCommunityRank(b.en)),
    ];
    // "SC Others" and "ST Others" are reserve-category buckets, not communities: the
    // real communities sit inside them as sub-communities. They keep their place in the
    // catalogue but close the list under their own headings, so a reader never sees a
    // bucket where a community should be. sort() is stable, so the alphabetical order
    // inside each part is kept.
    const groupRank = (community: { group?: "SC" | "ST" }) => (community.group === "SC" ? 1 : community.group === "ST" ? 2 : 0);
    return ordered.sort((a, b) => groupRank(a) - groupRank(b));
  }, [search, selectedLetter, selectedReligion, selectedGroup]);

  const availableLetters = [...new Set((directoryMode === "HUBS"
    ? EXTENDED_COMMUNITIES.map((community) => community.englishName)
    : REGISTRATION_COMMUNITIES.map((community) => community.en))
    .map((name) => name.trim().charAt(0).toUpperCase()).filter(Boolean))].sort((a, b) => a.localeCompare(b, "en"));
  const resultCount = directoryMode === "HUBS" ? filteredCastes.length : filteredRegistrationOptions.length;
  const resultTotal = directoryMode === "HUBS" ? EXTENDED_COMMUNITIES.length : REGISTRATION_COMMUNITIES.length;
  const hasActiveFilters = Boolean(search.trim()) || selectedLetter !== "ALL"
    || (directoryMode === "HUBS" && (selectedCat !== "ALL" || selectedLink !== "ALL"));

  const changeDirectoryMode = (mode: DirectoryMode) => {
    setDirectoryMode(mode);
    setSelectedLetter("ALL");
    if (mode === "REGISTRATION") {
      setSelectedCat("ALL");
      setSelectedLink("ALL");
    }
  };

  const clearDirectoryFilters = () => {
    setSearch("");
    setSelectedLetter("ALL");
    setSelectedCat("ALL");
    setSelectedLink("ALL");
  };

  /* Filters and search cover every community and step paging aside while active;
     otherwise this page renders only its own slice into the HTML. */
  const castesFiltered = search.trim() !== "" || selectedLetter !== "ALL"
    || selectedCat !== "ALL" || selectedLink !== "ALL";
  const castesSlice = paginate(filteredCastes, page, CASTES_PAGE_SIZE);
  const listedHubs = castesFiltered ? filteredCastes : castesSlice.items;

  return (
    <div className="mv-community-workspace min-h-dvh pb-36 bg-[#FCFBF8]">
      {/* HERO SECTION */}
      <section className="maroon-gradient text-white border-b-4 border-gold/40">
        <div className="max-w-6xl mx-auto px-4 py-12">
          <Reveal>
            <div className="inline-flex items-center gap-2 rounded-full border border-white/25 bg-white/15 px-4 py-1.5 text-xs font-bold shadow-sm">
              👑 {te ? "రిజిస్ట్రీలో ఉన్న సమాజం హబ్‌లు" : "Registry-backed community hubs"} • {te ? "ప్రతి హబ్‌కు వధువు / వరుడు మార్గాలు" : "Bride and groom routes for each hub"}
            </div>

            <h1 className="mt-4 max-w-4xl text-3xl font-black tracking-tight sm:text-4xl md:text-5xl">
              {te ? "కులం / సమాజం హబ్‌లు — సంబంధాలు వెతకండి" : "Caste & Community Hubs — Explore Matches"}
            </h1>

            <p className="mt-3 max-w-3xl text-sm leading-relaxed text-white/90 md:text-base">
              {te ? (
                <>కాన్ఫిగర్ చేసిన ఛానల్ రిజిస్ట్రీలోని {EXTENDED_COMMUNITIES.length} హబ్‌లను చూడండి లేదా {CASTES_DETAILED.length} ప్రస్తుత నమోదు ఎంపికల జాబితాకు మారండి. ఇవి అధికారికంగా సంపూర్ణ జాబితాలు కావు. బాహ్య లింకుల అందుబాటు తనిఖీ చేయబడదు.</>
              ) : (
                <>Browse {EXTENDED_COMMUNITIES.length} hubs in the configured channel registry, or switch to the separate list of {CASTES_DETAILED.length} current registration options. Neither list is an exhaustive or official classification. External link availability is not monitored.</>
              )}
            </p>

            <div className="mt-5 grid max-w-4xl grid-cols-2 gap-2 sm:grid-cols-4">
              {[
                { value: EXTENDED_COMMUNITIES.length, en: "configured channel hubs", te: "రిజిస్ట్రీ సమాజం హబ్‌లు" },
                { value: CHANNEL_STATS.by_tier.L3_CASTE, en: "community-specific channel entries", te: "సమాజం-వారీ ఛానల్ ఎంట్రీలు" },
                { value: CASTES_DETAILED.length, en: "registration options", te: "నమోదు ఎంపికలు" },
                { value: "A–Z", en: "search and filter", te: "వెతకడం & వడపోత" },
              ].map((stat) => (
                <div key={stat.en} className="rounded-2xl border border-white/20 bg-white/10 px-3 py-2.5 backdrop-blur-sm">
                  <div className="text-lg font-black">{stat.value}</div>
                  <div className="text-[10px] font-semibold text-white/75 sm:text-[11px]">{te ? stat.te : stat.en}</div>
                </div>
              ))}
            </div>

            <div className="mt-6 flex max-w-2xl flex-col gap-2 sm:flex-row">
              <label htmlFor="community-directory-search" className="sr-only">{te ? "సమాజం హబ్‌లు, నమోదు ఎంపికలు లేదా ఉపసమాజాలను వెతకండి" : "Search hubs, registration options, or sub-communities"}</label>
              <input
                id="community-directory-search"
                type="search"
                autoComplete="off"
                placeholder={te ? "🔍 సమాజం / ఉపసమాజం పేరు" : "🔍 Search hubs, options, or sub-communities"}
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="min-h-12 min-w-0 flex-1 rounded-2xl border border-white/30 bg-white/15 px-4 py-3 text-sm text-white placeholder:text-white/70 shadow-inner transition focus:bg-white/25 focus:outline-none focus:ring-2 focus:ring-gold"
              />
              {search ? (
                <button type="button" onClick={() => setSearch("")} className="min-h-12 rounded-2xl border border-white/30 bg-white/15 px-4 py-2.5 text-xs font-bold text-white transition hover:bg-white/25 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-gold">
                  {te ? "వెతుకుడు తీసేయండి" : "Clear search"}
                </button>
              ) : null}
            </div>
          </Reveal>
        </div>
      </section>

      {/* MAIN CONTENT AREA */}
      <div className="max-w-6xl mx-auto px-4 py-10">
        <SectionHeading
          eyebrow={te ? "సమాజాలు & హబ్‌లు" : "Telugu Communities & Hubs"}
          title={te ? "మీ కులం ఎంచుకోండి — సంబంధాలు చూడండి" : "Select Your Community — Explore Alliances"}
          subtitle={directoryMode === "HUBS"
            ? (te ? "ప్రతి లిస్టు చేసిన హబ్‌కు వధువు, వరుడు మార్గాలు మరియు సంబంధాల వెతుకుడు." : "Each listed hub links to bride and groom pages plus profile discovery.")
            : (te ? "ప్రస్తుత నమోదు ఎంపికలు, వాటి ఉపసమాజాలు మరియు సభ్యుల ఎంటర్ చేసిన ప్రొఫైళ్లను చూడండి." : "Browse current registration choices, their sub-communities, and member-entered profile searches.")}
          telugu={te}
        />

        <section aria-labelledby="directory-view-heading" className="mt-6 rounded-3xl border border-amber-200 bg-white p-4 shadow-sm sm:p-5">
          <div className="flex flex-col gap-4 xl:flex-row xl:items-start xl:justify-between">
            <div className="min-w-0">
              <h2 id="directory-view-heading" className="text-sm font-black text-slate-900">
                {te ? "కేటలాగ్‌ను ఎంచుకోండి" : "Choose a directory view"}
              </h2>
              <p className="mt-1 max-w-2xl text-[11px] leading-relaxed text-slate-600">
                {directoryMode === "HUBS"
                  ? (te ? "ఈ హబ్‌లు మేము సెట్ చేసిన ఛానెల్ జాబితా ఆధారంగా ఉన్నాయి. వర్గ ట్యాగ్‌లు నావిగేషన్ కోసం మాత్రమే." : "These hubs come from the configured channel registry. Group tags are navigational, not official eligibility or verification labels.")
                  : (te ? `${CASTES_DETAILED.length} నమోదు ఎంపికలు మరియు వాటి ఉపసమాజాలను వెతకండి. ప్రత్యేక హబ్ లింకులు కాన్ఫిగర్ చేసిన చోట మాత్రమే చూపిస్తాం.` : `Search all ${CASTES_DETAILED.length} current registration choices and their listed sub-communities. Dedicated hub links appear only where configured.`)}
              </p>
            </div>
            <div className="grid w-full grid-cols-2 gap-2 xl:w-auto" role="group" aria-label={te ? "డైరెక్టరీ రకం" : "Directory source"}>
              <button
                type="button"
                aria-pressed={directoryMode === "HUBS"}
                onClick={() => changeDirectoryMode("HUBS")}
                className={`min-h-12 rounded-2xl border px-3 py-2 text-left text-xs font-extrabold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-maroon ${directoryMode === "HUBS" ? "maroon-gradient border-transparent text-white shadow-sm" : "border-slate-200 bg-slate-50 text-slate-700 hover:border-maroon/40"}`}
              >
                <span className="block">{te ? "సమాజం హబ్‌లు" : "Channel hubs"}</span>
                <span className="mt-0.5 block text-[10px] opacity-75">{EXTENDED_COMMUNITIES.length} {te ? "రిజిస్ట్రీ హబ్‌లు" : "configured hubs"}</span>
              </button>
              <button
                type="button"
                aria-pressed={directoryMode === "REGISTRATION"}
                onClick={() => changeDirectoryMode("REGISTRATION")}
                className={`min-h-12 rounded-2xl border px-3 py-2 text-left text-xs font-extrabold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-maroon ${directoryMode === "REGISTRATION" ? "maroon-gradient border-transparent text-white shadow-sm" : "border-slate-200 bg-slate-50 text-slate-700 hover:border-maroon/40"}`}
              >
                <span className="block">{te ? "రిజిస్టర్ సమాజం ఎంపికలు" : "Registration catalogue"}</span>
                <span className="mt-0.5 block text-[10px] opacity-75">{CASTES_DETAILED.length} {te ? "ఎంపికలు" : "current options"}</span>
              </button>
            </div>
          </div>

          {directoryMode === "HUBS" ? (
            <>
              <div className="mt-4 flex flex-col gap-3 border-t border-slate-100 pt-4 lg:flex-row lg:items-center lg:justify-between">
                <p className="max-w-xl text-[11px] leading-relaxed text-slate-600">
                  {te ? "OC / BC / SC / ST ట్యాగ్‌లు నావిగేషన్ కోసం మాత్రమే; అఫీషియల్ అర్హత లేదా కుల వెరిఫికేషన్ కావు." : "OC / BC / SC / ST tags are for navigation only; they are not official eligibility or caste-verification decisions."}
                </p>
                <div className="flex flex-wrap gap-2" role="group" aria-label={te ? "సమాజం వర్గం" : "Community group"}>
                  {CATEGORY_TABS.map((cat) => {
                    const count = cat.key === "ALL" ? EXTENDED_COMMUNITIES.length : EXTENDED_COMMUNITIES.filter((item) => item.category === cat.key).length;
                    return (
                      <button
                        type="button"
                        key={cat.key}
                        aria-pressed={selectedCat === cat.key}
                        onClick={() => setSelectedCat(cat.key)}
                        className={`min-h-10 rounded-full border px-3 py-2 text-[11px] font-extrabold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-maroon ${selectedCat === cat.key ? "maroon-gradient border-transparent text-white shadow-sm" : "border-slate-200 bg-slate-50 text-slate-700 hover:border-maroon/40 hover:bg-amber-50"}`}
                      >
                        {te ? cat.te : cat.en} <span className="opacity-75">{count}</span>
                      </button>
                    );
                  })}
                </div>
              </div>
              <div className="mt-3 flex flex-wrap items-center gap-2" role="group" aria-label={te ? "లిస్టు చేసిన బయటి లింక్ వడపోత" : "Filter by listed external destination"}>
                <span className="mr-1 text-[10px] font-bold uppercase tracking-wide text-slate-500">{te ? "లింకులు" : "Listed links"}</span>
                {LINK_TABS.map((tab) => (
                  <button
                    type="button"
                    key={tab.key}
                    aria-pressed={selectedLink === tab.key}
                    onClick={() => setSelectedLink(tab.key)}
                    className={`min-h-10 rounded-xl border px-3 py-2 text-[11px] font-bold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-maroon ${selectedLink === tab.key ? "border-[#7A0C2E] bg-rose-50 text-[#7A0C2E]" : "border-slate-200 bg-white text-slate-600 hover:border-maroon/40"}`}
                  >
                    {te ? tab.te : tab.en}
                  </button>
                ))}
              </div>
            </>
          ) : (
            <div className="mt-4 rounded-2xl border border-slate-100 bg-slate-50 px-3 py-2.5">
              <div className="flex flex-wrap gap-1.5" role="group" aria-label={te ? "మతం ప్రకారం వడపోత" : "Filter by religion"}>
                {RELIGION_TABS.map((tab) => {
                  // The count is the number of cards this filter will show, so a member
                  // can see there is something behind a tab before opening it.
                  const count = tab.key === "ALL"
                    ? REGISTRATION_COMMUNITIES.length
                    : REGISTRATION_COMMUNITIES.filter((community) => community.religion === tab.key).length;
                  return (
                    <button
                      type="button"
                      key={tab.key}
                      aria-pressed={selectedReligion === tab.key}
                      onClick={() => setSelectedReligion(tab.key)}
                      className={`min-h-10 rounded-full border px-3 py-2 text-[11px] font-extrabold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-maroon ${selectedReligion === tab.key ? "border-transparent bg-[#7A0C2E] text-white shadow-sm" : "border-slate-200 bg-white text-slate-700 hover:border-maroon/40 hover:bg-amber-50"}`}
                    >
                      {te ? tab.te : tab.en} <span className="font-bold opacity-70">({count})</span>
                    </button>
                  );
                })}
              </div>
              <div className="mt-3 border-t border-slate-200 pt-2">
                <p className="text-[11px] font-bold text-slate-500">
                  {te ? "రిజర్వేషన్ వర్గం" : "Reservation category"}
                </p>
                <div className="mt-1.5 flex flex-wrap gap-1.5" role="group" aria-label={te ? "రిజర్వేషన్ వర్గం ప్రకారం వడపోత" : "Filter by reservation category"}>
                  {GROUP_TABS.map((tab) => (
                    <button
                      type="button"
                      key={tab.key}
                      aria-pressed={selectedGroup === tab.key}
                      onClick={() => setSelectedGroup(tab.key)}
                      className={`min-h-10 rounded-full border px-3 py-2 text-[11px] font-extrabold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-maroon ${selectedGroup === tab.key ? "border-transparent bg-[#7A0C2E] text-white shadow-sm" : "border-slate-200 bg-white text-slate-700 hover:border-maroon/40 hover:bg-amber-50"}`}
                    >
                      {te ? tab.te : tab.en}
                    </button>
                  ))}
                </div>
                <p className="mt-1.5 text-[11px] leading-relaxed text-slate-600">
                  {te ? "OC మరియు BC సమాజాలు తమ పేరుతోనే అక్షర క్రమ జాబితాలో ఉంటాయి; ఎస్సీ మరియు ఎస్టీ మాత్రమే బకెట్ కింద ఉంటాయి." : "OC and BC communities appear in the alphabetical list under their own names; only SC and ST are filed under a bucket."}
                </p>
              </div>
              <p className="mt-2 text-[11px] leading-relaxed text-slate-600">
                {te ? "ఈ లిస్ట్ హిందూ, ముస్లిం, క్రైస్తవ సమాజ ఎంపికలను చూపిస్తుంది; ఇది అన్ని సమాజాల అధికారిక జాబితా కాదు. క్రైస్తవ సభ్యులకు కుల నేపథ్యం సమాజం, డినామినేషన్ (చర్చి) వేరే ప్రశ్న." : "This list covers Hindu, Muslim and Christian community options; it is not an official or exhaustive catalogue. For Christian members the community is the caste background and the denomination (church) is a separate question."}
              </p>
            </div>
          )}

          <div className="mt-4 border-t border-slate-100 pt-3">
            <div className="mb-2 text-[10px] font-bold uppercase tracking-wide text-slate-500">{te ? "అక్షరం ద్వారా వడపోత" : "Filter alphabetically"}</div>
            <div className="flex flex-wrap gap-1.5" role="group" aria-label={te ? "అక్షర క్రమ వడపోత" : "Alphabetical community filter"}>
              {["ALL", ...availableLetters].map((letter) => (
                <button
                  type="button"
                  key={letter}
                  aria-pressed={selectedLetter === letter}
                  onClick={() => setSelectedLetter(letter)}
                  className={`min-h-9 min-w-9 rounded-lg border px-2.5 py-1.5 text-[10px] font-extrabold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-maroon ${selectedLetter === letter ? "border-[#7A0C2E] bg-rose-50 text-[#7A0C2E]" : "border-slate-200 bg-white text-slate-600 hover:border-maroon/40"}`}
                >
                  {letter === "ALL" ? (te ? "అన్నీ" : "All") : letter}
                </button>
              ))}
            </div>
          </div>

          <div className="mt-3 flex flex-wrap items-center justify-end gap-3">
            <span className="mr-auto text-[11px] font-bold text-slate-600" aria-live="polite">
              {directoryMode === "HUBS"
                ? (te ? `${resultCount} / ${resultTotal} హబ్‌లు` : `Showing ${resultCount} of ${resultTotal} channel hubs`)
                : (te ? `${resultCount} / ${resultTotal} నమోదు ఎంపికలు` : `Showing ${resultCount} of ${resultTotal} registration options`)}
            </span>
            {directoryMode === "HUBS" ? (
              <div className="flex gap-1 rounded-xl border border-slate-200 bg-slate-50 p-1" role="group" aria-label={te ? "హబ్ కార్డ్ లేఅవుట్" : "Hub layout"}>
                {(["GRID", "COMPACT"] as DirectoryLayout[]).map((option) => (
                  <button
                    type="button"
                    key={option}
                    aria-pressed={layout === option}
                    onClick={() => setLayout(option)}
                    className={`min-h-9 rounded-lg px-3 py-1.5 text-[10px] font-bold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-maroon ${layout === option ? "bg-white text-[#7A0C2E] shadow-sm" : "text-slate-600 hover:text-[#7A0C2E]"}`}
                  >
                    {option === "GRID" ? (te ? "కార్డ్‌లు" : "Cards") : (te ? "కాంపాక్ట్" : "Compact")}
                  </button>
                ))}
              </div>
            ) : null}
            {hasActiveFilters ? (
              <button type="button" onClick={clearDirectoryFilters} className="min-h-10 rounded-lg px-2.5 text-[11px] font-bold text-[#7A0C2E] underline underline-offset-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-maroon">
                {te ? "అన్ని ఫిల్టర్లు తీసేయండి" : "Clear filters"}
              </button>
            ) : null}
          </div>
        </section>

        {directoryMode === "HUBS" ? (
          <>
          <div className={`mt-6 grid gap-4 ${layout === "COMPACT" ? "grid-cols-1" : "sm:grid-cols-2 xl:grid-cols-3"}`}>
          {listedHubs.map((c, i) => {
            const brideLinks = getChannelLinks(c.route.bride?.key);
            const groomLinks = getChannelLinks(c.route.groom?.key);
            const brideTelegram = brideLinks.telegram;
            const groomTelegram = groomLinks.telegram;
            const brideWhatsApp = brideLinks.whatsapp;
            const groomWhatsApp = groomLinks.whatsapp;
            const matchesHref = c.matchQuery ? `/matches?caste=${encodeURIComponent(c.matchQuery)}` : "/matches";
            return (
              <Reveal key={c.key} delay={(i % 6) * 35}>
                {/* 180px ceiling at 390: this is the directory a reader scans, so an
                    entry carries the name, how many registration sub-communities the
                    hub has, and the two hub links. The Telegram / WhatsApp destinations,
                    the category badge and the matches CTA live on the hub page itself. */}
                <article className={`flex min-w-0 items-center justify-between gap-3 rounded-2xl border border-amber-200 bg-white px-4 py-3 shadow-sm transition hover:border-amber-400 hover:shadow-md ${layout === "COMPACT" ? "" : ""}`}>
                  <div className="min-w-0">
                    {/* Wraps rather than truncates: at 320 a clipped community name
                        is the one thing the entry cannot afford to lose. */}
                    <h3 lang={te ? "te-IN" : "en-IN"} className={`break-words text-sm font-black leading-snug text-[#7A0C2E] ${te ? "telugu" : ""}`}>
                      {te ? c.teluguName : c.englishName}
                    </h3>
                    <p className="mt-0.5 truncate text-[11px] font-semibold text-slate-500">
                      {c.subcastes.length
                        ? (te ? `${c.subcastes.length} ఉపసమాజ ఎంపికలు` : `${c.subcastes.length} sub-community options`)
                        : (te ? "స్వయంగా పేరు చెప్పుకోవచ్చు" : "Self-described name supported")}
                    </p>
                  </div>
                  <div className="flex shrink-0 items-center gap-1.5">
                    <Link href={`/castes/${buildSlug(c.key, "bride")}`} className="inline-flex min-h-10 items-center gap-1 rounded-xl bg-gradient-to-r from-[#7A0C2E] to-[#A0143A] px-3 text-[11px] font-extrabold text-white shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-maroon">
                      {te ? "వధువులు" : "Brides"}
                    </Link>
                    <Link href={`/castes/${buildSlug(c.key, "groom")}`} className="inline-flex min-h-10 items-center gap-1 rounded-xl border border-[#7A0C2E]/25 bg-rose-50 px-3 text-[11px] font-extrabold text-[#7A0C2E] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-maroon">
                      {te ? "వరులు" : "Grooms"}
                    </Link>
                  </div>
                </article>
              </Reveal>
            );
          })}
          </div>
          {!castesFiltered && <PaginationNav base="/castes" page={castesSlice.page} totalPages={castesSlice.totalPages} />}
          </>
        ) : null}

        {directoryMode === "REGISTRATION" ? (
          <>
          <div className="mt-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {(castesFiltered ? filteredRegistrationOptions : paginate(filteredRegistrationOptions, regPage, CASTES_PAGE_SIZE).items).map((community, i, list) => {
              const previous = i > 0 ? list[i - 1] : undefined;
              const startsGroup = Boolean(community.group) && community.group !== previous?.group;
              // A Hindu hub must not be offered to a Muslim or Christian entry that shares a name.
              const relatedHub = community.religion === "Hindu" ? hubForRegistrationOption(community.en) : undefined;
              const isSelfDescribed = community.en === OTHER_COMMUNITY_OPTION;
              const matchesHref = isSelfDescribed ? "/matches" : `/matches?caste=${encodeURIComponent(community.en)}`;
              return (
                <Fragment key={`${community.en}-wrap`}>
                {startsGroup && (
                  <h3 className="col-span-full mt-2 text-xs font-black uppercase tracking-wide text-[#7A0C2E]">
                    {community.group === "SC"
                      ? (te ? "SC సమాజాలు" : "SC communities")
                      : (te ? "ST తెగలు" : "ST communities")}
                  </h3>
                )}
                <Reveal key={community.en} delay={(i % 6) * 25}>
                  {/* 180px ceiling at 390: a directory entry is for scanning and
                      following. The sub-community list and the extra CTAs moved to the
                      community's own hub page, which this card links to. */}
                  <article className="flex min-w-0 items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white px-4 py-3 shadow-sm transition hover:border-amber-300 hover:shadow-md">
                    <div className="min-w-0">
                      <h3 lang={te ? "te-IN" : "en-IN"} className={`truncate text-sm font-black leading-snug text-[#7A0C2E] ${te ? "telugu" : ""}`}>
                        {te ? community.te : community.en}
                      </h3>
                      <p className="mt-0.5 truncate text-[11px] font-semibold text-slate-500">
                        {te ? (RELIGION_TELUGU[community.religion] || community.religion) : community.religion}
                        {" · "}
                        {community.subcastes.length
                          ? (te ? `${community.subcastes.length} ఉపసమాజాలు` : `${community.subcastes.length} sub-communities`)
                          : (te ? "ఉపసమాజ లిస్ట్ లేదు" : "No sub-community list")}
                      </p>
                    </div>
                    <div className="flex shrink-0 items-center gap-1.5">
                      {relatedHub ? (
                        <>
                          <Link href={`/castes/${buildSlug(relatedHub.key, "bride")}`} className="inline-flex min-h-10 items-center rounded-xl bg-[#7A0C2E] px-3 text-[11px] font-extrabold text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-maroon">
                            {te ? "వధువులు" : "Brides"}
                          </Link>
                          <Link href={`/castes/${buildSlug(relatedHub.key, "groom")}`} className="inline-flex min-h-10 items-center rounded-xl border border-[#7A0C2E]/25 bg-white px-3 text-[11px] font-extrabold text-[#7A0C2E] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-maroon">
                            {te ? "వరులు" : "Grooms"}
                          </Link>
                        </>
                      ) : (
                        <Link href={matchesHref} className="inline-flex min-h-10 items-center rounded-xl border border-amber-200 bg-amber-50 px-3 text-[11px] font-extrabold text-[#7A0C2E] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-maroon">
                          {te ? "సంబంధాలు" : "Matches"}
                        </Link>
                      )}
                    </div>
                  </article>
                </Reveal>
                </Fragment>
              );
            })}
          </div>
          {!castesFiltered && (() => {
            const reg = paginate(filteredRegistrationOptions, regPage, CASTES_PAGE_SIZE);
            if (reg.totalPages <= 1) return null;
            return (
              <nav aria-label={te ? "పేజీలు" : "Pages"} className="mt-6 flex items-center justify-center gap-3">
                <button type="button" disabled={reg.page <= 1} onClick={() => setRegPage(reg.page - 1)} className="min-h-10 rounded-xl border border-slate-200 bg-white px-4 text-xs font-extrabold text-[#7A0C2E] disabled:opacity-40">
                  {te ? "వెనుక" : "Previous"}
                </button>
                <span className="text-xs font-bold text-slate-600">{te ? `పేజీ ${reg.page} / ${reg.totalPages}` : `Page ${reg.page} of ${reg.totalPages}`}</span>
                <button type="button" disabled={reg.page >= reg.totalPages} onClick={() => setRegPage(reg.page + 1)} className="min-h-10 rounded-xl border border-slate-200 bg-white px-4 text-xs font-extrabold text-[#7A0C2E] disabled:opacity-40">
                  {te ? "తరువాత" : "Next"}
                </button>
              </nav>
            );
          })()}
          </>
        ) : null}

        {/* Empty state */}
        {resultCount === 0 && (
          <div className="mt-10 text-center p-10 bg-white rounded-3xl border border-gray-200 card-shadow">
            <div className="text-4xl">🔍</div>
            <div className={`font-extrabold text-gray-800 text-lg mt-3 ${te ? "telugu" : ""}`}>
              {te ? "ఈ వడపోతలకు సరిపడే సమాజాలు లేవు" : "No communities match these filters"}
            </div>
            <p className={`text-xs text-gray-500 mt-1 max-w-md mx-auto ${te ? "telugu" : ""}`}>
              {te ? "పేరు కనిపించకపోతే ఉచిత రిజిస్ట్రేషన్లో ‘ఇతర / మీరే రాసుకున్నది’ ఎంపికను ఎంచుకుని మీ సమాజం పేరును ఎంటర్ చేయండి." : "If you do not see a match, choose ‘Other / self-described’ during free registration and enter your community name."}
            </p>
            <Link href="/register" className="inline-block mt-5 maroon-gradient text-white font-bold px-6 py-3 rounded-2xl text-xs shadow-brand hover-lift">
              {te ? "📝 ఉచిత రిజిస్టర్" : "Register Free"}
            </Link>
          </div>
        )}

        {/* Bottom Navigation CTA Bar */}
        <div className="mt-12 p-6 bg-gradient-to-r from-[#7A0C2E] to-[#4A0018] rounded-3xl text-white shadow-xl flex flex-col md:flex-row items-center justify-between gap-4">
          <div>
            <div className={`text-lg font-extrabold ${te ? "telugu" : ""}`}>
              {te ? "మీ కులానికి సరిపోయే సంబంధాలు కావాలా?" : "Explore profiles by community"}
            </div>
            <div className={`text-xs text-white/80 mt-1 ${te ? "telugu" : ""}`}>
              {te ? "ఉచితంగా రిజిస్టర్ చేసుకోండి • మొదటి 3 ఆసక్తి రిక్వెస్ట్లు ఉచితం" : "Register for free • First 3 interest requests are free"}
            </div>
          </div>

          <div className="flex flex-wrap gap-2.5">
            <Link href="/register" className="gold-gradient text-maroon font-black px-6 py-3 rounded-2xl text-xs hover-lift shadow-md">
              {te ? "📝 ఉచిత రిజిస్టర్" : "📝 Register FREE"}
            </Link>
            <Link href="/channels" className="bg-white/15 hover:bg-white/25 border border-white/30 text-white font-bold px-5 py-3 rounded-2xl text-xs transition">
              📢 {CHANNEL_STATS.total} {te ? "పబ్లిక్ ఛానల్ జాబితాలు" : "public channel listings"}
            </Link>
          </div>
        </div>

      </div>
    </div>
  );
}

import LocaleAnchor from "@/components/LocaleAnchor";
