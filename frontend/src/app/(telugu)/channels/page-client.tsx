"use client";

import "@/components/community-workspace.css";
import { useEffect, useMemo, useState } from "react";
import Link from "@/components/LocaleLink";
import { ALL_CHANNELS, CHANNEL_STATS, CHANNEL_TIERS, Channel } from "@/lib/channels";
import { Duo } from "@/lib/duo";
import { useLang } from "@/lib/lang";
import { TelegramIcon, WhatsAppIcon } from "@/components/BrandIcons";
import { Megaphone } from "lucide-react";
import { resolveChannelLinks, useChannelDirectoryLinks } from "@/lib/channel-links";
import { paginate, pageSummary, DIRECTORY_PAGE_SIZE } from "@/lib/pagination";
import PaginationNav from "@/components/PaginationNav";

const CHANNEL_NAME_COLLATOR = new Intl.Collator("en", { sensitivity: "base", numeric: true });
const channelSortName = (name: string) => name.normalize("NFKD").replace(/^[^A-Za-z0-9]+/g, "").replace(/[^A-Za-z0-9]+/g, " ").trim();
const TELUGU_SCRIPT = /[\u0c00-\u0c7f]/;

function channelDisplayName(channel: Channel, telugu: boolean): string {
  if (telugu) return channel.name;
  // The registry label keeps its established English name before the separator;
  // links, usernames, and external destinations remain untouched.
  return channel.name.split("|")[0]?.trim() || "Channel listing";
}

// The registry keeps one mixed description per channel: Telugu for the label and
// the audience, English for the verification caveat. The English page drops the
// Telugu sentences, so the Telugu page must drop the English ones - but it must
// not lose the caveat with them, because the English page keeps it. The tier
// caveat below says the same thing as the English caveat for that tier and is
// always appended, so a Telugu reader is told exactly what an English reader is.
const TELUGU_CAVEAT: Record<string, string> = {
  L1_REGION:
    "ప్రాంతీయ జాబితా, సభ్యులు ఇచ్చిన ప్రొఫైల్స్ ఆధారంగా. వ్యక్తిగత వివరాలు స్వతంత్రంగా వెరిఫై చేయబడలేదు; లభ్యత, పోస్టింగ్ ఫ్రీక్వెన్సీ మారవచ్చు.",
  L2_RELIGION:
    "మతం, సమాజం వారీగా జాబితా. వ్యక్తిగత వివరాలు స్వతంత్రంగా వెరిఫై చేయబడలేదు; లభ్యత, పోస్టింగ్ ఫ్రీక్వెన్సీ మారవచ్చు.",
  L3_CASTE:
    "ఎంచుకున్న సమాజం వారీగా జాబితా. సమాజాల పేర్లు పూర్తి జాబితా కాదు; ప్రొఫైల్ వివరాలు, బయటి ఛానల్ లభ్యత స్వతంత్రంగా వెరిఫై చేయబడలేదు.",
};

function channelDisplayDescription(channel: Channel, telugu: boolean): string {
  if (telugu) {
    const teluguSentences = channel.desc
      .split(/(?<=[.!?])\s+/)
      .filter((sentence) => TELUGU_SCRIPT.test(sentence.trim()));
    const body = teluguSentences.join(" ").trim();
    const caveat = TELUGU_CAVEAT[channel.tier] || TELUGU_CAVEAT.L3_CASTE;
    return `${body} ${caveat}`.trim();
  }
  const englishSentences = channel.desc
    .split(/(?<=[.!?])\s+/)
    .filter((sentence) => !TELUGU_SCRIPT.test(sentence.trim()));
  if (englishSentences.length) return englishSentences.join(" ").trim();
  if (channel.tier === "L1_REGION") {
    return "Regional directory listing for member-submitted profiles. Personal details are not independently verified; availability and posting frequency may vary.";
  }
  if (channel.tier === "L2_RELIGION") {
    return "Religion and community directory listing. Personal details are not independently verified; availability and posting frequency may vary.";
  }
  return "Selected community directory listing. Community names are not exhaustive; profile details and external channel availability are not independently verified.";
}

export default function ChannelsPage({ page = 1 }: { page?: number }) {
  const { lang } = useLang();
  const te = lang === "te";
  const channelDirectory = useChannelDirectoryLinks();
  const [tier, setTier] = useState<string>("ALL");
  const [q, setQ] = useState("");
  const [gender, setGender] = useState<"all" | "Bride" | "Groom">("all");

  // ?tier=L3_CASTE / ?q=reddy — apply deep-linked filters after first paint.
  useEffect(() => {
    const sp = new URLSearchParams(window.location.search);
    const t = sp.get("tier");
    const query = sp.get("q");
    const frame = window.requestAnimationFrame(() => {
      if (t && ["L0_OFFICIAL", "L1_REGION", "L2_RELIGION", "L3_CASTE", "L4_SPECIAL"].includes(t)) setTier(t);
      if (query) setQ(query);
    });
    return () => window.cancelAnimationFrame(frame);
  }, []);

  const list = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return ALL_CHANNELS.filter((c) => {
      const searchable = `${c.key} ${c.name} ${c.username} ${c.desc} ${c.hashtags.join(" ")}`.toLowerCase();
      const audience = `${c.key} ${c.name} ${c.desc}`.toLowerCase();
      return (tier === "ALL" || c.tier === tier) &&
        (gender === "all" || audience.includes(gender.toLowerCase())) &&
        (!needle || searchable.includes(needle));
    }).sort((a, b) =>
      a.tier.localeCompare(b.tier) || CHANNEL_NAME_COLLATOR.compare(channelSortName(a.name), channelSortName(b.name))
    );
  }, [tier, q, gender]);

  const directoryCounts = useMemo(() => {
    const resolved = ALL_CHANNELS.map((channel) => resolveChannelLinks(channel, channelDirectory));
    return {
      telegram: resolved.filter((links) => Boolean(links.telegram)).length,
      whatsapp: resolved.filter((links) => links.whatsappIsDirect).length,
    };
  }, [channelDirectory]);

  // Home and directory use one shared, format-checked link policy.
  const getLinks = (c: Channel) => resolveChannelLinks(c, channelDirectory);

  /* A filter or a search means the reader asked for a subset, so the whole match
     set is shown and paging steps aside. Otherwise the page renders its own slice
     into the HTML, which is what gives a crawler distinct addresses. */
  const filtered = tier !== "ALL" || q.trim() !== "" || gender !== "all";
  const slice = paginate(list, page, DIRECTORY_PAGE_SIZE);
  const listedChannels = filtered ? list : slice.items;

  return (
    <div className="mv-community-workspace min-h-dvh bg-[#FFF8E7] p-4 pb-36">
      <div className="max-w-6xl mx-auto">
        {/* Header */}
        <div className="flex items-center justify-between mb-4 gap-2">
          <Link href="/" className="text-sm font-bold text-[#7A0C2E] shrink-0">← {te ? "హోమ్" : "Home"}</Link>
          <div className="font-bold text-[#7A0C2E] text-sm sm:text-base truncate"><Megaphone aria-hidden="true" className="mr-1.5 inline h-4 w-4 align-[-0.15em]" />{te ? "మా ఛానళ్లు" : "Our Channels"}</div>
          <Link href="/register" className="hidden min-[380px]:inline-flex min-h-10 items-center text-xs bg-[#7A0C2E] text-white px-3 py-1.5 rounded-full shrink-0 whitespace-nowrap">
            {te ? "ఉచిత రిజిస్టర్" : "Register FREE"}
          </Link>
        </div>

        {/* Hero + stats */}
        <div className="maroon-gradient rounded-[1.5rem] p-6 text-white">
          <h1 className="font-bold text-xl"><Megaphone aria-hidden="true" className="mr-2 inline h-5 w-5 align-[-0.15em]" /><Duo en="Mana Vivaha — Channel Directory" te="మన వివాహ — ఛానల్ డైరెక్టరీ" /></h1>
          <p className="text-xs sm:text-sm mt-2 opacity-90 leading-relaxed">
            {te
              ? <>ప్రొఫైల్ ఆమోదం తర్వాత, ప్రచురణ సెటప్, ఛానల్ అనుమతి ఉంటే సంబంధిత చోటుకు పోస్ట్ క్యూలో వెళ్లవచ్చు. సందేశం చేరుతుందని హామీ కాదు. ఇక్కడి Telegram/WhatsApp లింకులు పనిచేస్తున్నాయా అని మేము ఆటోమేటిక్‌గా తనిఖీ చేయము.</>
              : <>After profile approval, a post may be queued for relevant destinations if publishing is configured and the service has access. Delivery is not guaranteed. Telegram and WhatsApp link availability is not checked automatically.</>}
          </p>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mt-4">
            {[
              { l: te ? "జాబితాలు" : "Channel listings", v: CHANNEL_STATS.total },
              { l: te ? "Telegram లింకులు" : "Telegram links listed", v: directoryCounts.telegram },
              { l: te ? "WhatsApp ఛానల్ లింకులు" : "WhatsApp channel links", v: directoryCounts.whatsapp },
              { l: te ? "సమాజం-వారీ జాబితాలు" : "Community-specific listings", v: CHANNEL_STATS.by_tier.L3_CASTE },
            ].map((s) => (
              <div key={s.l} className="rounded-xl border border-white/10 bg-white/10 p-3 text-center backdrop-blur-sm">
                <div className="text-2xl font-extrabold text-[#D4AF37]">{s.v}</div>
                <div className="text-[11px] leading-snug">{s.l}</div>
              </div>
            ))}
          </div>
          <p className="mt-3 text-[10px] leading-relaxed text-white/75">
            {te
              ? "ఇవి జాబితాలో ఉన్న లింకులు మాత్రమే; అవి సరైన రూపంలో ఉన్నాయా అని చూస్తాం. Telegram/WhatsApp లింకులు పనిచేస్తున్నాయా అని ఈ పేజీ చెక్ చేయదు."
              : "Counts show format-validated directory links only; this page does not check Telegram or WhatsApp availability."}
          </p>
        </div>

        {/* Filters */}
        <div className="mt-4 bg-white rounded-[1.5rem] p-4 card-shadow">
          <input value={q} onChange={e => setQ(e.target.value)}
            placeholder={te ? "వెతకండి — రెడ్డి, NRI, బ్రాహ్మణ..." : "Search — Reddy, NRI, Brahmin..."}
            className="w-full p-3 rounded-xl bg-gray-50 border text-sm focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#7A0C2E]" aria-label={te ? "ఛానళ్లు వెతకండి" : "Search channels"} />
          <div className="flex flex-wrap gap-2 mt-3">
            <button type="button" aria-pressed={tier === "ALL"} onClick={() => setTier("ALL")}
              className={`min-h-9 px-3 py-1.5 rounded-full text-xs font-bold border ${tier === "ALL" ? "maroon-gradient text-white" : "bg-white"}`}>
              {te ? "అన్నీ" : "All"} ({ALL_CHANNELS.length})
            </button>
            {CHANNEL_TIERS.map(t => (
              <button key={t.key} type="button" aria-pressed={tier === t.key} onClick={() => setTier(t.key)}
                className={`min-h-9 px-3 py-1.5 rounded-full text-xs font-bold border ${tier === t.key ? "maroon-gradient text-white" : "bg-white"}`}>
                {te ? ((t.label_te as string) || t.label) : t.label} ({t.count})
              </button>
            ))}
          </div>
          <div className="flex flex-wrap gap-2 mt-2 items-center">
            <span className="text-[11px] font-bold text-gray-500">{te ? "రకం:" : "Type:"}</span>
            {(["all", "Bride", "Groom"] as const).map((g) => (
              <button key={g} type="button" aria-pressed={gender === g} onClick={() => setGender(g)}
                className={`min-h-9 px-3 py-1 rounded-full text-[11px] font-bold border ${gender === g ? "bg-[#7A0C2E] text-white" : "bg-white"}`}>
                {g === "all" ? (te ? "అన్నీ" : "All") : g === "Bride" ? (te ? "వధువు" : "Bride") : (te ? "వరుడు" : "Groom")}
              </button>
            ))}
            {(tier !== "ALL" || q || gender !== "all") && (
              <button type="button" onClick={() => { setTier("ALL"); setQ(""); setGender("all"); }}
                className="ml-auto min-h-9 rounded-full px-3 py-1 text-[11px] font-bold text-[#7A0C2E] underline underline-offset-2">
                {te ? "Filters clear చేయండి" : "Clear filters"}
              </button>
            )}
          </div>
          <p className="mt-3 text-[11px] font-medium text-slate-500" role="status" aria-live="polite">
            {filtered ? (te ? `${list.length} / ${ALL_CHANNELS.length} జాబితాలు చూపిస్తున్నాం` : `Showing ${list.length} of ${ALL_CHANNELS.length} channel listings`) : pageSummary(slice, te)}
          </p>
        </div>

        {/* Channel directory — links are listed but not reachability-checked */}
        {listedChannels.length > 0 && (
          <div className="mt-4 bg-white rounded-[1.5rem] p-5 card-shadow">
            <h2 className="font-bold text-[#7A0C2E] text-sm">{te ? `ఛానల్ జాబితాలు (${listedChannels.length})` : `Channel directory (${listedChannels.length})`}</h2>
            <p className="mt-1 text-[11px] text-slate-500 leading-relaxed">
              {te ? "ఇక్కడ ఉన్న ప్రతి ఎంట్రీ డైరెక్టరీలో లిస్ట్ అయింది అంతే — అది లైవ్ ఛానెల్ అని కాదు. లింక్ పని చేస్తోందా అని మేము ఆటోమేటిక్‌గా చెక్ చేయము. ఛానల్ కోసం యజమాని ఇచ్చిన ఇన్వైట్ లింక్ మాత్రమే చూపిస్తాం; సహాయ ఫోన్ నంబర్ ను ఛానల్ లింక్ గా వాడము." : "Every entry here is listed in the directory, and that is all it means — it is not a live channel, and we do not check automatically whether a link still works. We show only the invite link the owner configured; a support phone number is never used as a channel link."}
            </p>
            <div className="grid md:grid-cols-2 gap-3 mt-3">
              {listedChannels.map((c: Channel) => {
                const lnk = getLinks(c);
                return (
                  <div key={c.key} className="border border-green-300/60 bg-green-50/30 rounded-2xl p-3.5 shadow-sm hover:shadow-md transition">
                    <div className="flex justify-between items-start gap-2">
                      <div className="min-w-0 flex-1">
                        <div className="mv-channel-name font-bold text-[14px] text-[#7A0C2E]">{channelDisplayName(c, te)}</div>
                      </div>
                      <span className="text-[10px] px-2 py-0.5 rounded-full font-bold bg-slate-100 text-slate-600 whitespace-nowrap">{te ? "లిస్టులో ఉంది" : "LISTED"}</span>
                    </div>
                    <div className="mv-channel-description text-[11px] text-gray-600 mt-1">{channelDisplayDescription(c, te)}</div>
                    <div className="flex flex-wrap items-center gap-2 mt-3 pt-2 border-t border-green-200/40">
                      {lnk.telegram && (
                        <LocaleAnchor href={lnk.telegram} target="_blank" rel="noopener noreferrer"
                          aria-label={te ? `${channelDisplayName(c, te)} Telegram జాబితా తెరవండి` : `Open Telegram listing for ${channelDisplayName(c, te)}`}
                          className="inline-flex min-h-10 items-center gap-1.5 rounded-full bg-[#156F94] px-3.5 py-1.5 text-[11px] font-bold text-white shadow-soft transition hover:brightness-110 active:scale-95 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#7A0C2E]">
                          <TelegramIcon className="w-3.5 h-3.5" mono />
                          <span>{te ? "Telegram link" : "Open Telegram"}</span>
                        </LocaleAnchor>
                      )}
                      {lnk.whatsapp ? (
                        <LocaleAnchor href={lnk.whatsapp} target="_blank" rel="noopener noreferrer"
                          aria-label={lnk.whatsappIsDirect
                            ? (te ? `${channelDisplayName(c, te)} WhatsApp channel తెరవండి` : `Open WhatsApp channel for ${channelDisplayName(c, te)}`)
                            : (te ? `${channelDisplayName(c, te)} గురించి WhatsApp support ని అడగండి` : `Ask WhatsApp support about ${channelDisplayName(c, te)}`)}
                          className="inline-flex min-h-10 items-center gap-1.5 rounded-full bg-[#0b7d46] px-3.5 py-1.5 text-[11px] font-bold text-white shadow-soft transition hover:brightness-110 active:scale-95 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#7A0C2E]">
                          <WhatsAppIcon className="w-3.5 h-3.5" mono />
                          <span>{lnk.whatsappIsDirect ? (te ? "WhatsApp ఛానల్" : "WhatsApp Channel") : (te ? "WhatsApp support" : "WhatsApp Support")}</span>
                        </LocaleAnchor>
                      ) : lnk.telegram ? (
                        <span className="inline-flex min-h-10 items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-3.5 py-1.5 text-[11px] font-semibold text-slate-500"
                          title={te ? "ఈ channel కోసం WhatsApp invite లేదా support contact configure చేయలేదు" : "No WhatsApp invite or support contact is configured for this channel"}>
                          <WhatsAppIcon className="w-3.5 h-3.5" mono />
                          <span>{te ? "WhatsApp లింక్ ఇంకా లేదు" : "No WhatsApp link yet"}</span>
                        </span>
                      ) : (
                        <span className="inline-flex min-h-10 items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-3.5 py-1.5 text-[11px] font-semibold text-slate-500">
                          <span>{te ? "ఈ సమాజానికి ఇంకా ఛానల్ లింక్ లేదు" : "No channel link yet for this community"}</span>
                        </span>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {!filtered && <PaginationNav base="/channels" page={slice.page} totalPages={slice.totalPages} />}

        {list.length === 0 && (
          <div className="mt-4 bg-white rounded-[1.5rem] p-8 text-center text-sm text-gray-500">
            {te ? "ఈ ఫిల్టర్‌కు ఛానెళ్లు లేవు — వేరే ఫిల్టర్ ప్రయత్నించండి." : "No channels for this filter — try another"}
          </div>
        )}

        {/* Footer CTA */}
        <div className="mt-4 bg-white rounded-[1.5rem] p-6 card-shadow text-center">
          <div className="font-bold text-[#7A0C2E]">{te ? <>మన వివాహ — {CHANNEL_STATS.total} ఛానల్ listings</> : <>మన వివాహ — {CHANNEL_STATS.total} channel listings</>}</div>
          <div className="text-xs text-gray-500 mt-1">{te ? <>మొదటి 3 ఆసక్తి రిక్వెస్ట్‌లు ఉచితం • బయటి లింకులు పనిచేస్తున్నాయా అని ఆటోమేటిక్‌గా తనిఖీ చేయబడదు</> : <>First 3 interest requests free • external link availability is not checked automatically</>}</div>
          <div className="flex justify-center gap-3 mt-3">
            <Link href="/register" className="px-4 py-2 maroon-gradient text-white rounded-full text-xs font-bold">{te ? "FREE గా రిజిస్టర్ చెయ్యండి" : "Register FREE"}</Link>
            <Link href="/matches" className="px-4 py-2 border border-[#D4AF37] text-[#7A0C2E] rounded-full text-xs font-bold">{te ? "సంబంధాలు చూడండి" : "Browse matches"}</Link>
          </div>
        </div>
      </div>
    </div>
  );
}

import LocaleAnchor from "@/components/LocaleAnchor";
