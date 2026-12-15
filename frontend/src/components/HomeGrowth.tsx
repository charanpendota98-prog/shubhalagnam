"use client";
import FaithMark from "@/components/FaithMark";

/**
 * Homepage profile previews, member-submitted stories, and community links.
 * Copy distinguishes member-submitted details from independent identity checks.
 */
import { useEffect, useState } from "react";
import Link from "@/components/LocaleLink";
import { Duo, useDuo } from "@/lib/duo";
import { useLang } from "@/lib/lang";
import { apiGet } from "@/lib/api";
import Reveal from "@/components/Reveal";
import SectionHeading from "@/components/SectionHeading";
import { Gem, LogIn, UserPlus } from "lucide-react";
import PublicProfileTeaser, { type PublicTeaser } from "@/components/PublicProfileTeaser";

type Teaser = PublicTeaser;

type Story = {
  story_id?: string; couple_names?: string; text?: string; story_en?: string; story_te?: string;
  photo_url?: string; district?: string;
};

export function TeaserStrip() {
  const duo = useDuo();
  const { lang } = useLang();
  const te = lang === "te";
  const [rows, setRows] = useState<Teaser[]>([]);
  const [total, setTotal] = useState(0);
  useEffect(() => {
    void apiGet<{ teasers?: Teaser[]; total_approved?: number }>("/api/home/teasers?limit=8")
      .then(({ ok, data }) => {
        if (!ok || !Array.isArray(data?.teasers)) return;
        setRows(data.teasers);
        setTotal(Number(data?.total_approved ?? data.teasers.length) || 0);
      });
  }, []);
  if (!rows.length) return null;
  return (
    <section className="max-w-7xl mx-auto px-4 py-8">
      <Reveal>
        <SectionHeading
          eyebrow={duo("Member-submitted previews", "సభ్యులు సమర్పించిన ప్రివ్యూలు")}
          title={duo("See who is already here.", "ఇప్పటికే ఉన్న ప్రొఫైళ్లను చూడండి.")}
          subtitle={duo(
            total > 0
              ? `${total} approved member ${total === 1 ? "profile is" : "profiles are"} listed. Age, marital status and district are shown to everyone; a photo appears only when the member chose to show it. Name, community, education and contact open after free registration.`
              : "Age, marital status and district are shown to everyone; a photo appears only when the member chose to show it. Name, community, education and contact open after free registration. These previews are member-provided and are not independently verified.",
            "ఇప్పటికే ఆమోదించిన ప్రొఫైళ్లు ఇక్కడ కనిపిస్తాయి. వయస్సు, వైవాహిక స్థితి, జిల్లా అందరికీ కనిపిస్తాయి; సభ్యుడు అనుమతిస్తేనే ఫోటో కనిపిస్తుంది. పేరు, కులం, చదువు, సంప్రదింపు వివరాలు ఉచిత నమోదు తర్వాత మాత్రమే. ఈ ప్రివ్యూలు సభ్యులు అందించినవి; స్వతంత్రంగా ధ్రువీకరించినవి కావు.",
          )}
          telugu
        />
      </Reveal>
      <div className="mt-5 grid grid-cols-2 gap-3 md:grid-cols-4">
        {rows.map((t, i) => (
          <Reveal key={`${t.district || "p"}-${i}`} delay={i * 60}>
            <PublicProfileTeaser
              row={t}
              te={te}
              footer={(
                <Link href="/register" className="mt-auto block rounded-xl maroon-gradient py-2 text-center text-[12px] font-bold text-white">
                  <Duo en="Create a profile" te="ప్రొఫైల్ సృష్టించండి" />
                </Link>
              )}
            />
          </Reveal>
        ))}
      </div>
    </section>
  );
}

/* StoriesStrip removed: it duplicated the already-mounted HomeStories
   section (same /api/stories feed, same review disclaimer). */

export function ReligionsStrip() {
  const duo = useDuo();
  const items = [
    { icon: "hindu", en: "Hindu", te: "హిందూ", d: "Selected community labels A–Z; self-description is supported.", dTe: "ఎంచుకున్న సమాజాల పేర్లు A–Z; మీ సమాజాన్ని మీరే రాసుకోవచ్చు.", href: "/castes" },
    { icon: "muslim", en: "Muslim", te: "ముస్లిం", d: "Selected community groups; self-description is supported.", dTe: "ఎంచుకున్న సమాజ సమూహాలు; మీ సమాజాన్ని మీరే రాసుకోవచ్చు.", href: "/castes" },
    { icon: "christian", en: "Christian", te: "క్రిస్టియన్", d: "Selected denomination options; add a name if it is not listed.", dTe: "ఎంచుకున్న విభాగాలు (denominations); జాబితాలో లేకపోతే పేరు జోడించండి.", href: "/castes" },
  ];
  return (
    <section className="max-w-7xl mx-auto px-4 py-8">
      <Reveal>
        <SectionHeading
          eyebrow={duo("All faiths welcome", "అన్ని మతాలకు స్వాగతం")}
          title={duo("Hindu • Muslim • Christian", "హిందూ • ముస్లిం • క్రిస్టియన్")}
          subtitle={duo("Browse selected community labels and channel hubs. If yours is not shown, you can self-describe it during registration.", "ఎంపిక చేసిన సమాజం పేర్లు, channel hubs చూడండి. మీ పేరు కనిపించకపోతే నమోదులో స్వయంగా నమోదు చేయవచ్చు.")}
          telugu
        />
      </Reveal>
      <div className="mt-5 grid md:grid-cols-3 gap-4">
        {items.map((r, i) => (
          <Reveal key={r.en} delay={i * 80}>
            <Link href={r.href} className="block bg-white rounded-2xl p-5 border border-gold/25 card-shadow hover-lift h-full">
              <FaithMark kind={r.icon as "hindu" | "muslim" | "christian"} className="h-9 w-9 text-[#7A0C2E]" />
              <div className="font-bold text-maroon text-[17px] mt-2"><Duo en={r.en} te={r.te} /></div>
              <div className="text-[12px] text-gray-600 mt-1"><Duo en={r.d} te={r.dTe} /></div>
              <div className="mt-2 text-[12px] font-bold text-maroon"><Duo en="Browse castes →" te="కులాలు చూడండి →" /></div>
            </Link>
          </Reveal>
        ))}
      </div>
    </section>
  );
}

export function FinalCta() {
  const duo = useDuo();
  return (
    <section className="max-w-7xl mx-auto px-4 py-10">
      <div className="rounded-3xl maroon-gradient text-white p-6 md:p-10 text-center shadow-brand">
        <Gem className="mx-auto h-9 w-9 text-amber-200" aria-hidden="true" />
        <h2 className="mt-2 text-2xl md:text-3xl font-bold">
          <Duo en="Start your search for a meaningful connection." te="అర్థవంతమైన పరిచయం కోసం మీ అన్వేషణను ప్రారంభించండి." />
        </h2>
        <p className="mt-2 text-[13px] md:text-sm opacity-90 telugu">
          {duo("Create a profile to get started. After owner acceptance, contact details appear in accepted-request account views; notification delivery is not guaranteed.",
               "ప్రొఫైల్ సృష్టించి ప్రారంభించండి. ప్రొఫైల్ యజమాని అంగీకరించాక అంగీకరించిన రిక్వెస్ట్‌ల పేజీలో సంప్రదింపు వివరాలు కనిపిస్తాయి; సందేశం చేరుతుందని హామీ లేదు.")}
        </p>
        <div className="mt-5 flex flex-wrap justify-center gap-3">
          <Link href="/register" className="px-7 py-3.5 rounded-full gold-gradient text-maroon text-sm font-bold shadow-soft">
            <UserPlus className="mr-1 inline h-4 w-4" aria-hidden="true" /><Duo en="Register FREE" te="ఉచిత రిజిస్ట్రేషన్" />
          </Link>
          <Link href="/login" className="px-7 py-3.5 rounded-full bg-white/15 border border-white/40 text-white text-sm font-bold">
            <LogIn className="mr-1 inline h-4 w-4" aria-hidden="true" /><Duo en="Member Login" te="సభ్యుల లాగిన్" />
          </Link>
        </div>
      </div>
    </section>
  );
}
