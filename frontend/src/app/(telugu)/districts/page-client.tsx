"use client";

import { paginate, DIRECTORY_PAGE_SIZE } from "@/lib/pagination";
import PaginationNav from "@/components/PaginationNav";
import "@/components/community-workspace.css";

import { useState, useMemo } from "react";
import Link from "@/components/LocaleLink";
import { useLang } from "@/lib/lang";
import { Landmark, Search, Sparkles, MapPin, Heart, PencilLine, Plane, Waves, Mountain, Building2 } from "lucide-react";
import type { ReactNode } from "react";
import {
  TS_DISTRICTS_DETAILED,
  AP_DISTRICTS_DETAILED,
  OTHER_LOCATIONS,
  DISTRICT_TELUGU,
  DistrictDetail,
  sortUniqueOptions,
} from "@/lib/telugu-data";

const TS_DISTRICT_COUNT = TS_DISTRICTS_DETAILED.length;
const AP_DISTRICT_COUNT = AP_DISTRICTS_DETAILED.length;
const INDIA_DISTRICT_COUNT = TS_DISTRICT_COUNT + AP_DISTRICT_COUNT;
const OTHER_LOCATION_COUNT = OTHER_LOCATIONS.length;

const REGION_ICON: Record<string, ReactNode> = {
  city: <Building2 aria-hidden="true" className="h-4 w-4" />,
  wave: <Waves aria-hidden="true" className="h-4 w-4" />,
  hills: <Mountain aria-hidden="true" className="h-4 w-4" />,
  temple: <Landmark aria-hidden="true" className="h-4 w-4" />,
  plane: <Plane aria-hidden="true" className="h-4 w-4" />,
};

/** The hub subtitle names the hub's districts, in the same Telugu the chips under it use,
 *  read from the district data rather than typed here: one district cannot appear in two
 *  spellings on one page, and the subtitle cannot drift from the pills. */
function regionDescTe(reg: { districts: string[]; descTeSuffix?: string }) {
  const names = reg.districts.map((d) => DISTRICT_TELUGU[d] || d);
  const list = names.length <= 1
    ? names.join("")
    : `${names.slice(0, -1).join(", ")} & ${names[names.length - 1]}`;
  return reg.descTeSuffix ? `${list} ${reg.descTeSuffix}` : list;
}

const REGIONS = [
  {
    id: "hyderabad",
    icon: "city",
    titleTe: "హైదరాబాద్ & సైబరాబాద్ IT హబ్",
    titleEn: "Hyderabad & Cyberabad IT Hub",
    descTe: "గ్రేటర్ హైదరాబాద్‌లో సాఫ్ట్‌వేర్, IT, MNC ఉద్యోగుల కుటుంబాల సంబంధాలు.",
    descEn: "Software, High-income IT & Corporate matches across Greater Hyderabad",
    districts: sortUniqueOptions(["Hyderabad", "Rangareddy", "Medchal-Malkajgiri", "Sangareddy"]),
    tag: "High Tech & MNCs",
    tagTe: "IT, MNC ఉద్యోగాలు",
  },
  {
    id: "godavari",
    icon: "wave",
    titleTe: "గోదావరి & కోస్తా ఆంధ్ర సంబంధాలు",
    titleEn: "Godavari & Coastal Andhra Hub",
    descTe: "గోదావరి డెల్టా మరియు కోస్తా ఆంధ్రలోని సంప్రదాయ, స్థిరపడిన కుటుంబాల సంబంధాలు.",
    descEn: "Traditional, Affluent & Cultured families from Godavari delta & coastal belt",
    districts: sortUniqueOptions(["East Godavari", "West Godavari", "Dr. B.R. Ambedkar Konaseema", "Kakinada", "Eluru", "Krishna", "NTR"]),
    tag: "Auspicious & Cultural",
    tagTe: "సంప్రదాయ కుటుంబాలు",
  },
  {
    id: "rayalaseema",
    icon: "hills",
    titleTe: "రాయలసీమ రత్నాల సీమ సంబంధాలు",
    titleEn: "Rayalaseema Regional Matrimony",
    descTe: "రాయలసీమలోని డాక్టర్లు, ప్రభుత్వ ఉద్యోగులు, వ్యాపార కుటుంబాల సంబంధాలు.",
    descEn: "Prestigious families, Doctors, Govt Officers & Business alliances",
    districts: sortUniqueOptions(["Tirupati", "Chittoor", "Kurnool", "Nandyal", "Ananthapuramu", "Sri Sathya Sai", "YSR Kadapa", "Annamayya"]),
    tag: "Royal Heritage",
    tagTe: "రాజ వారసత్వం",
  },
  {
    id: "north_ts",
    icon: "temple",
    titleTe: "ఉత్తర & మధ్య తెలంగాణ సంబంధాలు",
    titleEn: "North & Central Telangana Hub",
    descTe: "ఉత్తర, మధ్య తెలంగాణలోని ప్రభుత్వ ఉద్యోగులు, ఉపాధ్యాయులు, వ్యాపారులు, వ్యవసాయ కుటుంబాల సంబంధాలు.",
    descEn: "Govt employees, Teachers, Businessmen & Agricultural families",
    districts: sortUniqueOptions(["Warangal", "Hanamkonda", "Karimnagar", "Nizamabad", "Khammam", "Nalgonda", "Siddipet", "Jagtial", "Kamareddy", "Suryapet"]),
    tag: "Rich Traditions",
    tagTe: "సంప్రదాయ బలం",
  },
  {
    id: "nri",
    icon: "plane",
    titleTe: "USA / UK / Australia & Gulf NRI సంబంధాలు",
    titleEn: "Global Telugu NRI Matrimony",
    descTe: "విదేశాల్లో ఉద్యోగం చేసే తెలుగు కుటుంబాల సంబంధాలు.",
    descEn: "Global Telugu professionals working abroad looking for authentic roots",
    descTeSuffix: "NRI తెలుగు వారు",
    districts: sortUniqueOptions(["USA / United States", "United Kingdom (UK)", "Canada", "Australia", "UAE / Dubai", "Other Country", "Other Indian State"]),
    tag: "Global Telugu",
    tagTe: "ప్రపంచ తెలుగు",
  },
];

export default function DistrictsPage({ page = 1 }: { page?: number }) {
  const { lang } = useLang();
  const te = lang === "te";

  const [activeTab, setActiveTab] = useState<"all" | "TS" | "AP" | "Other">("all");
  const [searchQuery, setSearchQuery] = useState("");

  const allDistricts: DistrictDetail[] = useMemo(() => {
    return [...TS_DISTRICTS_DETAILED, ...AP_DISTRICTS_DETAILED, ...OTHER_LOCATIONS]
      .sort((a, b) => a.en.localeCompare(b.en, "en", { sensitivity: "base" }));
  }, []);

  const filteredDistricts = useMemo(() => {
    return allDistricts.filter((d) => {
      if (activeTab !== "all" && d.state !== activeTab) return false;
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase().trim();
        const matchesEn = d.en.toLowerCase().includes(q);
        const matchesTe = d.te.toLowerCase().includes(q);
        const matchesDisp = d.display.toLowerCase().includes(q);
        return matchesEn || matchesTe || matchesDisp;
      }
      return true;
    });
  }, [allDistricts, activeTab, searchQuery]);

  /* Same rule as the channel directory: a filter or a search means the reader
     asked for a subset, so the whole match set shows and paging steps aside;
     otherwise this page renders only its own slice into the HTML. */
  const filtered = activeTab !== "all" || searchQuery.trim() !== "";
  const slice = paginate(filteredDistricts, page, DIRECTORY_PAGE_SIZE);
  const listed = filtered ? filteredDistricts : slice.items;

  return (
    <div className="mv-community-workspace min-h-dvh bg-[#FFFDF9] pb-24">
      {/* ================= HERO HEADER ================= */}
      <section className="relative overflow-hidden bg-gradient-to-br from-[#4A0518] via-[#6B0C27] to-[#8C1438] text-white py-12 px-4 border-b-4 border-gold">
        <div className="max-w-6xl mx-auto text-center space-y-4 relative z-10">
          <div className="inline-flex max-w-[94vw] items-center gap-2 px-4 py-1.5 rounded-full bg-gold/20 border border-gold/40 text-center text-amber-200 text-xs font-black tracking-wide uppercase shadow-sm">
            <span><Landmark aria-hidden="true" className="h-5 w-5" /></span>
            <span>{te ? "తెలంగాణ & ఆంధ్రప్రదేశ్ జిల్లా నెట్‌వర్క్" : "District matchmaking, Telangana & Andhra Pradesh"}</span>
          </div>

          <h1 className="text-2xl sm:text-4xl md:text-5xl font-black tracking-tight leading-tight telugu text-white">
            {te ? <>మీ సొంత జిల్లా & మండలంలోనే... <br className="hidden sm:inline" />
              <span className="text-amber-300">వివాహ సంబంధాలను కనుగొనండి</span></> : <>Find meaningful matches{" "}<br className="hidden sm:inline" />
              <span className="text-amber-300">in your district and region</span></>}
          </h1>

          <p className="max-w-3xl mx-auto text-xs sm:text-sm md:text-base text-rose-100/90 leading-relaxed font-medium">
            {te
              ? `తెలంగాణలోని ${TS_DISTRICT_COUNT} జిల్లాలు మరియు ఆంధ్రప్రదేశ్‌లోని ${AP_DISTRICT_COUNT} జిల్లాల ప్రాంతీయ ఎంపికలు; ఇతర నగరాలు, NRI ప్రాంతాలు కూడా అందుబాటులో ఉన్నాయి.`
              : `Browse regional options across ${TS_DISTRICT_COUNT} Telangana and ${AP_DISTRICT_COUNT} Andhra Pradesh districts, plus other Indian and NRI locations.`}
          </p>

          {/* Quick State Pills */}
          <div className="flex flex-wrap items-center justify-center gap-2.5 pt-3">
            {[
              { id: "all", l: te ? `మొత్తం (${INDIA_DISTRICT_COUNT} జిల్లాలు + NRI)` : `All (${INDIA_DISTRICT_COUNT} districts + NRI)`, count: INDIA_DISTRICT_COUNT },
              { id: "TS", l: te ? `తెలంగాణ (${TS_DISTRICT_COUNT} జిల్లాలు)` : `Telangana (${TS_DISTRICT_COUNT})`, count: TS_DISTRICT_COUNT },
              { id: "AP", l: te ? `ఆంధ్రప్రదేశ్ (${AP_DISTRICT_COUNT} జిల్లాలు)` : `Andhra Pradesh (${AP_DISTRICT_COUNT})`, count: AP_DISTRICT_COUNT },
              { id: "Other", l: te ? `ఇతర ప్రాంతాలు (${OTHER_LOCATION_COUNT})` : `Other & NRI locations (${OTHER_LOCATION_COUNT})`, count: OTHER_LOCATION_COUNT },
            ].map((tab) => (
              <button type="button"
                key={tab.id}
                aria-pressed={activeTab === tab.id}
                onClick={() => setActiveTab(tab.id as any)}
                className={`px-4 py-2 rounded-2xl text-xs sm:text-sm font-bold transition shadow-sm ${
                  activeTab === tab.id
                    ? "gold-gradient text-maroon font-black scale-105"
                    : "bg-white/15 text-white hover:bg-white/25 border border-white/20"
                }`}
              >
                <span className="inline-flex items-center gap-1.5">
                  {tab.id === "TS" ? <span aria-hidden="true" className="h-2 w-2 rounded-full bg-rose-500" />
                    : tab.id === "AP" ? <span aria-hidden="true" className="h-2 w-2 rounded-full bg-blue-500" />
                    : tab.id === "Other" ? <Plane aria-hidden="true" className="h-3 w-3" />
                    : <Sparkles aria-hidden="true" className="h-3 w-3" />}
                  {tab.l}
                </span>
              </button>
            ))}
          </div>
        </div>
      </section>

      {/* ================= MAIN CONTENT ================= */}
      <div className="max-w-7xl mx-auto px-4 py-8 space-y-8">
        
        {/* Search Bar */}
        <div className="bg-white rounded-3xl p-4 sm:p-5 border border-gold/30 card-shadow flex flex-col sm:flex-row items-center justify-between gap-3">
          <div className="relative w-full sm:w-96">
            <span className="absolute left-3.5 top-3 text-slate-400"><Search aria-hidden="true" className="h-4 w-4" /></span>
            <input aria-label={te ? "జిల్లా పేరుతో వెతకండి" : "Search by district name"}
              type="text"
              placeholder={te ? "జిల్లా పేరుతో వెతకండి" : "Search by district name"}
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full bg-slate-50 border border-slate-200 rounded-2xl pl-10 pr-4 py-2.5 text-xs sm:text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-maroon"
            />
          </div>

          <div role="status" className="text-xs font-bold text-slate-600 flex items-center gap-2">
            <span>{te ? "రిజల్ట్స్:" : "Results:"}</span>
            <span className="bg-amber-100 text-maroon px-3 py-1 rounded-full font-black text-xs border border-gold/40">
              {filteredDistricts.length} {te ? (activeTab === "TS" || activeTab === "AP" ? "జిల్లాలు" : "ప్రాంతాలు") : (activeTab === "TS" || activeTab === "AP" ? "districts" : "locations")}
            </span>
          </div>
        </div>

        {/* 🌟 5 REGIONAL SPOTLIGHT CLUSTERS */}
        {!searchQuery && activeTab === "all" && (
          <div className="space-y-4">
            <h2 className="text-lg sm:text-xl font-black text-navy flex items-center gap-2">
              <span><Sparkles aria-hidden="true" className="h-5 w-5" /></span>
              <span>{te ? "ప్రముఖ ప్రాంతీయ వివాహ విభాగాలు" : "Regional Matchmaking Hubs"}</span>
            </h2>

            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {REGIONS.map((reg) => (
                <div
                  key={reg.id}
                  className="bg-white rounded-3xl p-5 border border-gold/30 card-shadow hover:border-gold hover:shadow-xl transition flex flex-col justify-between space-y-4"
                >
                  <div className="space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="text-[10px] font-black uppercase px-2.5 py-0.5 rounded-full bg-amber-50 text-maroon border border-gold/40">
                        {te ? reg.tagTe : reg.tag}
                      </span>
                    </div>
                    <h3 className={`font-black text-base text-navy ${te ? "telugu" : ""}`} lang={te ? "te-IN" : "en-IN"}><span className="mr-1.5 inline-flex align-middle text-maroon">{REGION_ICON[reg.icon] ?? null}</span>{te ? reg.titleTe : reg.titleEn}</h3>
                    <p className={`text-xs text-slate-600 leading-relaxed ${te ? "telugu" : ""}`} lang={te ? "te-IN" : "en-IN"}>{te ? reg.descTe : reg.descEn}</p>
                    {te ? <p className="text-xs leading-relaxed text-slate-500 telugu" lang="te-IN">{regionDescTe(reg)}</p> : null}

                    {/* Quick District Pills */}
                    <div className="flex flex-wrap gap-1.5 pt-2">
                      {reg.districts.slice(0, 4).map((d) => (
                        <Link
                          key={d}
                          href={`/matches?district=${encodeURIComponent(d)}`}
                          className="text-[11px] font-semibold bg-slate-50 hover:bg-amber-50 hover:text-maroon border border-slate-200 px-2.5 py-1 rounded-xl text-slate-700 transition"
                        >
                          <MapPin aria-hidden="true" className="mr-1 inline h-3 w-3" />
                          {te ? (DISTRICT_TELUGU[d] || d) : d}
                        </Link>
                      ))}
                    </div>
                  </div>

                  <Link
                    href={`/matches?district=${encodeURIComponent(reg.districts.join(","))}`}
                    className="w-full text-center py-2.5 rounded-xl maroon-gradient text-white font-bold text-xs shadow-xs hover:brightness-110 transition flex items-center justify-center gap-1.5"
                  >
                    <span>{te ? "ఈ ప్రాంత సంబంధాలు చూడండి" : "View matches in this region"}</span>
                    <span>→</span>
                  </Link>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* ================= DISTRICTS INTERACTIVE GRID ================= */}
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-lg sm:text-xl font-black text-navy flex items-center gap-2">
              <span><Landmark aria-hidden="true" className="h-5 w-5" /></span>
              <span>
                {activeTab === "TS"
                  ? te ? `తెలంగాణ జిల్లాలు (${TS_DISTRICT_COUNT})` : `Telangana districts (${TS_DISTRICT_COUNT})`
                  : activeTab === "AP"
                  ? te ? `ఆంధ్రప్రదేశ్ జిల్లాలు (${AP_DISTRICT_COUNT})` : `Andhra Pradesh districts (${AP_DISTRICT_COUNT})`
                  : activeTab === "Other"
                  ? te ? "ఇతర భారతీయ & NRI ప్రాంతాలు" : "Other Indian and NRI locations"
                  : te ? `అన్ని జిల్లాలు & ఇతర ప్రాంతాలు (${INDIA_DISTRICT_COUNT} + NRI)` : `Districts & other locations (${INDIA_DISTRICT_COUNT} + NRI)`}
              </span>
            </h2>
          </div>

          {!filtered && <PaginationNav base="/districts" page={slice.page} totalPages={slice.totalPages} />}

          {filteredDistricts.length === 0 ? (
            <div className="rounded-2xl border border-amber-200 bg-white p-5 text-slate-700">
              <p>{te ? "ఈ వడపోతలకు ప్రాంతాలు కనిపించలేదు." : "No locations match these filters."}</p>
              <button type="button" onClick={() => { setSearchQuery(""); setActiveTab("all"); }} className="mt-3 rounded-xl bg-maroon px-4 py-2 font-bold text-white">{te ? "వడపోతలను డిలీట్ చేయండి" : "Clear filters"}</button>
            </div>
          ) : null}
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3.5">
            {listed.map((d) => (
              <div
                key={d.en}
                className="bg-white rounded-2xl p-4 border border-gold/25 card-shadow hover:border-gold hover:shadow-md transition flex flex-col justify-between space-y-3"
              >
                <div>
                  <div className="flex items-center justify-between">
                    <span
                      className={`text-[9.5px] font-black px-2 py-0.5 rounded-full ${
                        d.state === "TS"
                          ? "bg-rose-50 text-rose-800 border border-rose-200"
                          : d.state === "AP"
                          ? "bg-blue-50 text-blue-800 border border-blue-200"
                          : "bg-purple-50 text-purple-800 border border-purple-200"
                      }`}
                    >
                      <span className="inline-flex items-center gap-1">
                        <span aria-hidden="true" className={`h-2 w-2 rounded-full ${d.state === "TS" ? "bg-rose-500" : d.state === "AP" ? "bg-blue-500" : "bg-purple-500"}`} />
                        {d.state === "TS" ? (te ? "తెలంగాణ" : "Telangana") : d.state === "AP" ? (te ? "ఆంధ్రప్రదేశ్" : "Andhra Pradesh") : (te ? "NRI / ఇతర" : "NRI / Other")}
                      </span>
                    </span>
                    <span className="text-[10.5px] font-mono text-slate-400"><MapPin aria-hidden="true" className="mr-1 inline h-3 w-3" />{te ? "ప్లేస్" : "Location"}</span>
                  </div>

                  <h4 className={`font-black text-base text-navy mt-2 ${te ? "telugu" : ""}`} lang={te ? "te-IN" : "en-IN"}>{te ? d.te : d.en}</h4>
                  {te && <p className="text-xs font-semibold text-slate-500">{d.en}</p>}
                </div>

                <div className="mv-district-actions pt-2 border-t border-slate-100 flex items-center gap-2">
                  <Link
                    href={`/matches?district=${encodeURIComponent(d.en)}`}
                    className="flex-1 text-center py-2 px-3 rounded-xl bg-amber-50 hover:bg-amber-100 text-maroon font-bold text-xs border border-gold/40 transition shadow-xs"
                  >
                    <><Heart aria-hidden="true" className="mr-1 inline h-4 w-4" />{te ? "సంబంధాలు చూడండి" : "View matches"}</>
                  </Link>

                  <Link
                    href={`/register?district=${encodeURIComponent(d.en)}`}
                    className="py-2 px-3 rounded-xl maroon-gradient text-white font-bold text-xs shadow-xs hover:brightness-110 transition"
                    title={te ? "ఈ జిల్లా నుండి రిజిస్టర్ అవ్వండి" : "Register from this district"}
                  >
                    <><PencilLine aria-hidden="true" className="mr-1 inline h-4 w-4" />{te ? "రిజిస్టర్" : "Register"}</>
                  </Link>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Bottom Banner */}
        <div className="maroon-gradient rounded-3xl p-6 sm:p-8 text-white shadow-xl flex flex-col md:flex-row items-center justify-between gap-4 text-center md:text-left">
          <div className="space-y-1.5">
            <h3 className="text-lg sm:text-xl font-black text-amber-200">
              {te ? "మీ జిల్లాలో సరైన సంబంధం వెతుకుతున్నారా?" : "Looking for a match in your district?"}
            </h3>
            <p className="text-xs sm:text-sm text-rose-100 max-w-xl">
              {te ? "ఈరోజే మన వివాహ ప్లాట్‌ఫారమ్‌పై ఉచితంగా రిజిస్టర్ చేసుకోండి. మీ కులం, గోత్రం మరియు ప్రాంతానికి సరిపోయే సంబంధాలను కనుగొనండి." : "Register for free with Mana Vivaha and explore profiles that match your community, gothram, and location."}
            </p>
          </div>

          <Link
            href="/register"
            className="px-6 py-3 rounded-2xl gold-gradient text-maroon font-black text-xs sm:text-sm shadow-lg hover-lift shrink-0"
          >
            <><PencilLine aria-hidden="true" className="mr-1 inline h-4 w-4" />{te ? "ఉచిత రిజిస్టర్" : "Register free"}</>
          </Link>
        </div>
      </div>
    </div>
  );
}
