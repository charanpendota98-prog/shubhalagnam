"use client";

import { apiDisplayMessage, readApiJson } from "@/lib/api";
/**
 * 🏪 HOME VENDORS SHOWCASE — పెళ్లి సేవలు & వెండర్లు
 * ===================================================
 * Shows only vendors returned by the directory API; never substitutes fabricated businesses.
 */
import { useEffect, useState } from "react";
import Link from "@/components/LocaleLink";
import { useLang } from "@/lib/lang";
import { VendorCategoryIcon, hasVendorCategoryIcon } from "@/lib/vendor-category-icon";
import { WhatsAppIcon } from "@/components/BrandIcons";
import { safeWhatsAppPhoneLink } from "@/lib/wa";
import { Button, PillScroller } from "@/components/ui";
import { CardSkeletonList } from "@/components/Skeletons";
import ListStatusAnnouncer from "@/components/ListStatusAnnouncer";
import { IndianRupee, Lightbulb, MapPin, Megaphone, Store } from "lucide-react";
import { readStateAttrs } from "@/lib/read-state.mjs";

type Vendor = {
  id: string;
  business_name: string;
  category: string;
  category_te: string;
  category_en?: string;
  icon: string;
  city: string;
  district: string;
  service_areas: string;
  price_range: string;
  about: string;
  experience_years: string;
  listing_details_reviewed: boolean;
  package: string;
  whatsapp_link: string;
  whatsapp_link_en?: string;
  whatsapp_link_te?: string;
  call_link: string;
};

const CATEGORY_LABELS_EN: Record<string, string> = {
  catering: "Catering", photography: "Photography", videography: "Videography",
  decorations: "Decorations & flowers", banquet_hall: "Function hall / banquet",
  tent_house: "Tent house", pandit: "Pandit / priest", jewellery: "Jewellery",
  bridal_wear: "Bridal & groom wear", makeup: "Makeup & beautician",
  mehendi: "Mehendi artist", music_dj: "DJ & band", invitations: "Invitations & printing",
  cars_travel: "Cars & travel", wedding_planner: "Wedding planner / event",
  bakery_cake: "Bakery & cake", gifts_hampers: "Gifts & hampers", honeymoon_travel: "Honeymoon packages",
};

function categoryLabel(vendor: Vendor, te: boolean): string {
  if (te) return vendor.category_te || CATEGORY_LABELS_EN[vendor.category] || vendor.category;
  const englishCategory = apiDisplayMessage({ message_en: vendor.category_en }, false, "");
  const fallback = CATEGORY_LABELS_EN[vendor.category]
    || String(vendor.category || "").replace(/_/g, " ").replace(/\b[a-z]/g, (letter) => letter.toUpperCase());
  return englishCategory || apiDisplayMessage({ message_en: fallback }, false, "Wedding service");
}

const CATEGORY_CHIPS = [
  { key: "all", label_te: "అన్నీ (All)", label_en: "All" },
  { key: "photography", label_te: "ఫోటోగ్రఫీ", label_en: "Photography" },
  { key: "catering", label_te: "విందు భోజనం", label_en: "Catering" },
  { key: "decorations", label_te: "అలంకరణలు", label_en: "Decorations" },
  { key: "makeup", label_te: "మేకప్ & బ్యూటీ", label_en: "Makeup" },
  { key: "banquet_hall", label_te: "కళ్యాణ మండపం", label_en: "Function Hall" },
  { key: "wedding_planner", label_te: "ప్లానర్స్", label_en: "Planners" },
];

export default function HomeVendorsShowcase({ initialEmpty = true }: { initialEmpty?: boolean | null } = {}) {
  const { lang } = useLang();
  const te = lang === "te";
  const [vendors, setVendors] = useState<Vendor[]>([]);
  // The empty state is the DEFAULT first paint, not a fallback for a failed read. The shell
  // always says "No vendor listings yet" and the browser replaces it with real listings when a
  // read succeeds, so the prerendered bytes are the same whether the backend answered at build
  // time or not. That is the whole point: no store-derived state in the static HTML.
  const [loading, setLoading] = useState(initialEmpty !== true);
  // #749 removed the server read from this component's caller: the shell is the empty state and
  // the browser fills it, so the prerendered bytes no longer depend on the backend. That makes the
  // BUILD-time state byte-identical by construction - and it leaves the RUNTIME case as the
  // dishonest one, where a failed fetch would leave "No vendor listings yet" standing: a claim
  // about the directory made by a read that never happened. So the marker follows the browser's
  // answer: absent from the served bytes, set when the fetch fails, cleared when it succeeds. A
  // caller passing null explicitly is still degraded from the first paint, which keeps the prop's
  // three states meaningful.
  const [serverDegraded, setServerDegraded] = useState(initialEmpty === null);
  const [activeCat, setActiveCat] = useState<string>("all");

  useEffect(() => {
    const controller = new AbortController();
    const load = async () => {
      try {
        const response = await fetch("/api/vendors?limit=12", { signal: controller.signal, cache: "no-store" });
        if (!response.ok) return;
        const data = await readApiJson(response);
        if (!controller.signal.aborted && data?.success && Array.isArray(data.vendors)) {
          setVendors(data.vendors);
          setServerDegraded(false);
        }
      } catch {
        // API/offline: never fabricate vendor cards, and do not let the empty state speak for a
        // read that failed - mark it and say so.
        if (!controller.signal.aborted) setServerDegraded(true);
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    };
    void load();
    return () => controller.abort();
  }, []);

  const filteredVendors = (activeCat === "all"
    ? vendors
    : vendors.filter((v) => v.category === activeCat)).slice(0, 3);

  return (
    <section className="max-w-7xl mx-auto px-4 py-4" {...(serverDegraded ? readStateAttrs("home-vendors") : {})}>
      <div className="rounded-3xl border border-gold/40 bg-gradient-to-b from-white via-[#FFFDF8] to-[#FFF9EE] p-5 sm:p-7 shadow-sm">
        
        {/* Header */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 border-b border-gold/20 pb-4">
          <div>
            <div className="inline-flex items-center gap-1.5 px-3 py-0.5 rounded-full text-[11px] font-black uppercase bg-amber-100 text-maroon border border-amber-300">
              <Store className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{te ? "పెళ్లి సేవల డైరెక్టరీ" : "WEDDING SERVICES DIRECTORY"}</span>
            </div>
            <h2 className="text-xl sm:text-2xl font-black text-[#7A0C2E] mt-1.5">
              {te ? "మీ శుభకార్యానికి పెళ్లి సేవలు" : "Wedding Services & Vendors"}
            </h2>
            <p className="text-xs text-gray-600 mt-0.5">
              {te
                ? "ఫోటోగ్రఫీ, క్యాటరింగ్, అలంకరణలు, మేకప్, కళ్యాణ మండపాలు & పండితులు — అందుబాటులో ఉన్న contact optionsను చూడండి."
                : "Photography, catering, decorations, makeup and function halls — see the contact options each vendor has provided."}
            </p>
            <p className="mt-1.5 max-w-3xl text-[11px] leading-relaxed text-gray-600">
              {te
                ? "₹149 ప్యాకేజీ ఒకరోజు ప్రైవేట్‌గా పంచుకోగల ప్రచార కిట్ మాత్రమే; డైరెక్టరీ జాబితా కాదు. మొదటి డైరెక్టరీ జాబితా ప్లాన్ Basic ₹499 నుంచి. బయటి పోస్టింగ్ లేదా రీచ్‌కు హామీ లేదు."
                : "The ₹149 option is a one-day private share-ready promo kit, not a directory listing. The first directory-listing plan is Basic at ₹499. No external post or reach is guaranteed."}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 md:justify-end">
            <Link
              href="/vendors/campaign"
              className="inline-flex min-h-10 items-center justify-center px-4 py-2 rounded-xl bg-gradient-to-r from-amber-500 to-yellow-500 text-[#7A0C2E] text-xs font-black shadow-xs hover:shadow-md transition whitespace-nowrap"
            >
              <Megaphone className="mr-1 inline h-3.5 w-3.5" aria-hidden="true" />{te ? "ప్రచార options చూడండి" : "Explore promotion options"}
            </Link>
            <Link
              href="/vendors"
              className="inline-flex min-h-10 items-center justify-center px-4 py-2 rounded-xl border border-maroon/30 hover:bg-maroon-soft text-maroon text-xs font-bold transition whitespace-nowrap"
            >
              {te ? "అన్ని సేవలు →" : "View All →"}
            </Link>
          </div>
        </div>

        {/* Category Filters — one-line pills on a horizontally scrollable rail.
            The rail (PillScroller) keeps every chip at its natural width and
            shows an edge fade on whichever side still has more categories. */}
        <PillScroller
          label={te ? "వెండర్ category filters" : "Vendor category filters"}
          className="py-3"
          fadeFrom="var(--ds-surface-sunken)"
        >
          {CATEGORY_CHIPS.map((c) => (
            <button
              key={c.key}
              type="button"
              aria-pressed={activeCat === c.key}
              onClick={() => setActiveCat(c.key)}
              className={`pill whitespace-nowrap ${activeCat === c.key ? "pill--on" : "pill--quiet"}`}
            >
              <VendorCategoryIcon slug={c.key} className="h-3.5 w-3.5" />
              <span>{te ? c.label_te : c.label_en}</span>
            </button>
          ))}
        </PillScroller>

        {/* One region for the directory read. It carries both ends, and the
            empty case is a loaded message rather than a status that mounts
            already holding text - a region born with text is not announced. The
            skeleton list is aria-hidden and aria-busy now, so it is not a second
            live region announcing the same load. */}
        <ListStatusAnnouncer
          testId="status-home-vendors"
          state={loading ? "loading" : "ready"}
          loading={te ? "వెండర్లు లోడ్ అవుతున్నాయి." : "Loading vendors."}
          loaded={filteredVendors.length === 0
            ? (te ? "వెండర్లు లోడ్ అయ్యాయి. ఈ ఎంపికకు ఇంకా జాబితా ఏదీ లేదు." : "Vendors loaded. No listings in this filter yet.")
            : (te ? `వెండర్లు లోడ్ అయ్యాయి: ${filteredVendors.length}.` : `Vendors loaded: ${filteredVendors.length}.`)}
        />

        {/* Vendors Grid */}
        {loading ? <CardSkeletonList n={3} announce={false} />
          : filteredVendors.length === 0 ? (
            /* Honest empty state: nothing is listed for this filter yet, and we
               say exactly that instead of inventing vendor cards. The artwork
               is drawn here, not a stock photo. */
            <div className="mv-empty mt-2">
              <svg className="mv-empty__art" width="74" height="74" viewBox="0 0 96 96" fill="none" aria-hidden="true">
                <path d="M16 40h64l-6-14H22l-6 14Z" stroke="currentColor" strokeWidth="2.2" strokeLinejoin="round" />
                <path d="M20 40v34h56V40" stroke="currentColor" strokeWidth="2.2" strokeLinejoin="round" />
                <path d="M40 74V54h16v20" stroke="currentColor" strokeWidth="2" />
                <path d="M16 40c0 4 3.6 7 8 7s8-3 8-7M32 40c0 4 3.6 7 8 7s8-3 8-7M48 40c0 4 3.6 7 8 7s8-3 8-7M64 40c0 4 3.6 7 8 7s8-3 8-7" stroke="currentColor" strokeWidth="1.4" opacity="0.55" />
                <circle cx="48" cy="18" r="2.6" fill="#D4AF37" />
              </svg>
              <p className="ds-empty__title">{serverDegraded
                ? (te ? "వెండర్ల జాబితా ఇప్పుడు లోడ్ కాలేదు" : "The vendor listings could not be loaded just now")
                : vendors.length === 0
                ? (te ? "ఇంకా ఎలాంటి జాబితా లేదు" : "No vendor listings yet")
                : (te ? "ఈ ఎంపికకు ఇంకా జాబితా ఏదీ లేదు" : "No listings in this category yet")}</p>
              <p className="ds-empty__text">
                {serverDegraded
                  ? (te
                    ? "ఇది జాబితా లేదు అని కాదు — ఇప్పుడు చదవలేకపోయాం. కొద్దిసేపటి తర్వాత ప్రయత్నించండి."
                    : "This does not mean there are none - the list could not be read just now. Please try again in a moment.")
                  : vendors.length === 0
                  ? (te
                    ? "వెండర్లు పంపిన జాబితాలు మాత్రమే ఇక్కడ కనిపిస్తాయి. మొత్తం డైరెక్టరీని చూడండి లేదా మీ వ్యాపారాన్ని యాడ్ చేయండి."
                    : "Only vendor-submitted listings appear here. View the whole directory, or add your own business.")
                  : (te
                    ? "ఈ విభాగంలో ఇంకా జాబితా లేదు. అన్ని విభాగాలు చూడండి లేదా మీ వ్యాపారాన్ని యాడ్ చేయండి."
                    : "Nothing is listed in this category yet. See every category, or add your own business.")}
              </p>
              <div className="flex flex-wrap justify-center gap-2 pt-1">
                <Button href="/vendors" variant="outline">{te ? "అన్ని సేవలు చూడండి" : "View all services"}</Button>
                <Button href="/vendors/register" variant="secondary">{te ? "మీ వ్యాపారాన్ని చేర్చండి" : "Add your business"}</Button>
              </div>
            </div>
          )
          : <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 mt-2">
          {filteredVendors.map((v) => {
            const englishValue = (value: unknown) => apiDisplayMessage({ message_en: value }, false, "");
            const location = te ? (v.city || v.district) : englishValue(v.city || v.district);
            const about = te ? v.about : englishValue(v.about);
            const priceRange = te ? v.price_range : englishValue(v.price_range);
            const experience = te ? v.experience_years : englishValue(v.experience_years);
            return (
            <div
              key={v.id}
              className="rounded-2xl border border-gold/30 bg-white p-4 shadow-xs hover:shadow-md transition flex flex-col justify-between group"
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <span className="w-10 h-10 rounded-xl bg-amber-50 border border-gold/40 flex items-center justify-center text-xl shrink-0">
                      {hasVendorCategoryIcon(v.category) ? <VendorCategoryIcon slug={v.category} className="h-5 w-5 text-maroon" /> : null}
                    </span>
                    <div>
                      <h3 className="font-extrabold text-sm text-[#0F1F3C] group-hover:text-maroon transition line-clamp-1">
                        {v.business_name}
                      </h3>
                      <p className="text-[11px] text-gray-500 font-semibold">
                        {categoryLabel(v, te)}{location ? <> · <MapPin className="inline h-3 w-3 -mt-0.5" aria-hidden="true" /> {location}</> : ""}
                      </p>
                    </div>
                  </div>

                  {v.listing_details_reviewed && (
                    <span className="px-2 py-0.5 rounded-full bg-emerald-50 border border-emerald-300 text-emerald-800 text-[10px] font-bold shrink-0" title={te ? "పంపిన జాబితా వివరాలపై staff రివ్యూ మాత్రమే; ఐడీ, లైసెన్స్ లేదా సేవా నాణ్యతకు హామీ కాదు." : "Staff reviewed the submitted listing details only; this does not certify identity, licensing, or service quality."}>
                      {te ? "Listing వివరాలు రివ్యూ చేశారు" : "Listing details reviewed"}
                    </span>
                  )}
                </div>

                {about && <p className="text-xs text-gray-600 mt-2.5 line-clamp-2 leading-relaxed">{about}</p>}

                {(priceRange || experience) && (
                  <div className="mt-2.5 pt-2 border-t border-gray-100 flex flex-wrap items-center justify-between gap-1 text-[11px]">
                    {priceRange && <span className="inline-flex items-center gap-1 break-words font-bold text-maroon"><IndianRupee className="h-3 w-3" aria-hidden="true" />{priceRange}</span>}
                    {experience && <span className="break-words text-gray-500 font-semibold">{te ? "వెండర్ తెలిపిన అనుభవం" : "Vendor-reported experience"}: {experience}</span>}
                  </div>
                )}
              </div>

              {/* Action Buttons */}
              <div className="grid grid-cols-2 gap-2 mt-3 pt-2">
                {safeWhatsAppPhoneLink(String(te ? (v.whatsapp_link_te || v.whatsapp_link || "") : (v.whatsapp_link_en || ""))) ? (
                  <LocaleAnchor href={safeWhatsAppPhoneLink(String(te ? (v.whatsapp_link_te || v.whatsapp_link || "") : (v.whatsapp_link_en || ""))) || ""} target="_blank" rel="noopener noreferrer"
                    aria-label={te ? `${v.business_name} కు WhatsApp enquiry పంపండి` : `Send a WhatsApp enquiry to ${v.business_name}`}
                    className="min-h-10 py-2 px-3 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs flex items-center justify-center gap-1.5 transition text-center">
                    <WhatsAppIcon className="w-3.5 h-3.5 fill-current" aria-hidden="true" />
                    <span>{te ? "వాట్సాప్ విచారణ" : "WhatsApp enquiry"}</span>
                  </LocaleAnchor>
                ) : <span className="min-h-10 py-2 px-3 rounded-xl bg-gray-100 text-gray-500 text-xs text-center flex items-center justify-center">{te ? "సంప్రదింపు అందుబాటులో లేదు" : "Contact unavailable"}</span>}
                <Link
                  href={`/vendors/${v.id}`}
                  className="min-h-10 py-2 px-3 rounded-xl border border-gold/60 hover:bg-amber-50 text-maroon font-bold text-xs text-center transition flex items-center justify-center"
                >
                  {te ? "వివరాలు చూడండి" : "View details"}
                </Link>
              </div>
            </div>
            );
          })}
        </div>}

        <p className="mt-3 text-center text-[11px] leading-relaxed text-gray-500">
          {te ? "వెండర్లు పంపిన జాబితాలు. వివరాల రివ్యూ ఐడీ, లైసెన్స్ లేదా సేవా నాణ్యతకు హామీ కాదు; బుకింగ్‌కు ముందు స్వయంగా కన్ఫర్మ్ చేయండి." : "Vendor-submitted listings. A details review does not certify identity, licensing, or service quality; confirm independently before booking."}
        </p>

        {/* Footer Banner Inside Card */}
        <div className="mt-4 p-3 bg-gradient-to-r from-amber-100/60 via-orange-50 to-amber-100/60 rounded-2xl border border-amber-200/80 flex flex-col sm:flex-row items-center justify-between gap-2 text-center sm:text-left">
          <p className="text-xs text-[#7A0C2E] font-bold">
            <Lightbulb className="mr-1 inline h-3.5 w-3.5" aria-hidden="true" />{te ? "మీరు పెళ్లి సేవలు అందించే వ్యాపారస్తులా? వెండర్ ప్యాకేజీలు, ధరలు, అర్హత చూడండి." : "Are you a wedding vendor? Review the available packages, pricing and eligibility."}
          </p>
          <Link
            href="/vendors/register"
            className="shrink-0 px-3.5 py-1.5 rounded-xl bg-[#7A0C2E] hover:bg-[#5C0822] text-white font-bold text-xs transition"
          >
            {te ? "Vendor ప్యాకేజీs చూడండి →" : "View vendor packages →"}
          </Link>
        </div>

      </div>
    </section>
  );
}

import LocaleAnchor from "@/components/LocaleAnchor";
