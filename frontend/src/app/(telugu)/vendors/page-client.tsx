"use client";

import "@/components/partner-workspace.css";
import { BarChart3, Check, Crown, IndianRupee, Link2, LoaderCircle, MapPin, Megaphone, MessageCircle, Plus, RefreshCw, Search, Star, Store, Target, TriangleAlert } from "lucide-react";
import { VendorCategoryIcon } from "@/lib/vendor-category-icon";
import { isLimitation, packagePerks } from "@/lib/vendor-perks";
import SceneStage from "@/components/SceneStage";

import { apiDisplayMessage, readApiJson } from "@/lib/api";
/**
 * 🏪 VENDOR DIRECTORY — మన వివాహ
 * ================================
 *  • Vendor categories and searchable business listings
 *  • Paid listing/placement packages with prices from the API
 *  • Vendor enquiries, owner dashboard, and share-ready promo assets
 *  • External channel posting and WhatsApp delivery are not implied by a listing
 */
import { useEffect, useMemo, useRef, useState } from "react";
import Link from "@/components/LocaleLink";
import { Duo, useDuo } from "@/lib/duo";
import { useLang } from "@/lib/lang";
import { safeWhatsAppPhoneLink } from "@/lib/wa";

type Cat = { key: string; en: string; te: string; icon: string; count?: number };
type Vendor = any;
const EMPTY_VENDOR_LIST: Vendor[] = [];

/* One sentence for a directory that has no listings yet. It says what the page is and
   what it is waiting for, instead of counting eighteen empty categories at a couple
   who came looking for a photographer. The vendor offer below it is unchanged. */
const NO_LISTINGS_LEAD_TE = "ఇది మన వివాహ వెండర్ జాబితా. ఇంకా ఒక్క వ్యాపారం నమోదు కాలేదు — మొదటి జాబితా ఇక్కడ కనిపించిన రోజు ఈ పేజీ డైరెక్టరీ అవుతుంది.";
const NO_LISTINGS_LEAD_EN = "This is the Mana Vivaha vendor list. No business is listed yet; the day the first listing appears here, this page becomes the directory.";

type InitialDirectory = {
  directory?: any | null;
  packages?: any | null;
  categories?: Cat[] | null;
};

export default function VendorsPage({ initial }: { initial?: InitialDirectory }) {
  const duo = useDuo();
  const { lang } = useLang();
  const te = lang === "te";
  const englishText = (value: unknown, fallback = "") => typeof value === "number"
    ? String(value)
    : apiDisplayMessage({ message_en: value }, false, fallback);
  // Server-rendered first paint: the directory, packages and categories arrive as
  // props, so the page is complete before any JavaScript runs. The fetches below
  // still run for filters and for the retry button.
  const [data, setData] = useState<any>(initial?.directory ?? null);
  const [pkgs, setPkgs] = useState<any>(initial?.packages ?? null);
  const [cats, setCats] = useState<Cat[]>(initial?.categories ?? []);
  const [cat, setCat] = useState("");
  const [district, setDistrict] = useState("");
  const [q, setQ] = useState("");
  const [loading, setLoading] = useState(!initial?.directory);
  const [copied, setCopied] = useState("");
  const [listError, setListError] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [packageState, setPackageState] = useState(initial?.packages ? "ready" : "loading");
  const skipServerDirectoryFetch = useRef(Boolean(initial?.directory));
  const skipServerPackagesFetch = useRef(Boolean(initial?.packages));

  useEffect(() => {
    if (skipServerPackagesFetch.current) { skipServerPackagesFetch.current = false; return; }
    fetch("/api/vendors/categories").then((r) => readApiJson(r)).then((d) => setCats(d.categories || [])).catch(() => { });
    fetch("/api/vendors/packages").then((r) => readApiJson(r)).then(d => { if (!d?.success || !Array.isArray(d.packages)) throw new Error("Unavailable"); setPkgs(d); setPackageState("ready"); }).catch(() => { setPkgs(null); setPackageState("failed"); });
  }, []);

  useEffect(() => {
    if (skipServerDirectoryFetch.current) { skipServerDirectoryFetch.current = false; setLoading(false); return; }
    let active = true; setLoading(true); setListError(false); setData(null);
    const params = new URLSearchParams();
    if (cat) params.set("category", cat);
    if (district) params.set("district", district);
    if (q) params.set("q", q);
    fetch(`/api/vendors?${params.toString()}`)
      .then((r) => readApiJson(r))
      .then(d => { if (!d?.success || !Array.isArray(d.vendors)) throw new Error("Unavailable"); if (active) setData(d); })
      .catch(() => { if (active) setListError(true); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [cat, district, q, attempt]);

  const vendors: Vendor[] = data?.vendors ?? EMPTY_VENDOR_LIST;
  const promoKit = (pkgs?.packages || []).find((p: any) => p.code === "V_SINGLE_POST");
  const listingPrices = (pkgs?.packages || []).filter((p: any) => !["V_SINGLE_POST", "V_STATUS_BLAST"].includes(p.code)).map((p: any) => Number(p.price)).filter((price: number) => Number.isFinite(price));
  const promoKitPrice = Number.isFinite(Number(promoKit?.price)) ? promoKit.price : (te ? "కన్ఫర్మ్ అవ్వలేదు" : "unconfirmed");
  const listingStart = listingPrices.length ? Math.min(...listingPrices) : (te ? "కన్ఫర్మ్ అవ్వలేదు" : "unconfirmed");
  const districts = useMemo(() => {
    const set = new Set<string>();
    vendors.forEach((v) => v.district && set.add(v.district));
    return Array.from(set).sort((a, b) => a.localeCompare(b)).slice(0, 14);
  }, [vendors]);
  const visibleDistricts = te ? districts : districts.filter((value) => englishText(value));
  // The CTA names the cheapest listing. Share-kit codes are not listings, so they
  // are excluded the same way listingPrices excludes them above.
  const fromPrice = listingPrices.length ? Math.min(...listingPrices) : Infinity;
  const categoryName = (item: Cat) => te
    ? item.te || item.en
    : englishText(item.en, item.key.replace(/_/g, " "));

  /* A confirmed zero, with no filter applied, is the only state that counts as "this
     directory has no listings". A filtered zero, a failed read, or an unknown read is a
     different message and keeps the normal page. */
  const directoryEmpty = !loading && !listError && !cat && !district && !q.trim()
    && typeof data?.total === "number" && data.total === 0 && vendors.length === 0;

  const copy = (t: string, k: string) => {
    navigator.clipboard?.writeText(t);
    setCopied(k);
    setTimeout(() => setCopied(""), 1500);
  };

  return (
    <div className="mv-partner-workspace min-h-dvh bg-cream pb-36">
      {/* HERO */}
      <section className="relative isolate">
        <SceneStage
          eyebrow="Mana Vivaha · Vendors"
          title={<>
                <Store aria-hidden="true" className="mr-2 inline h-6 w-6 text-gold" /><Duo en="Wedding Vendors" te="పెళ్లి వెండర్లు" /> — <span className="text-gold">{duo("everything for your wedding, one place", "పెళ్లికి కావాల్సినవన్నీ ఒకేచోట")}</span>
              </>}
          lead={<>{typeof promoKitPrice === "number" && typeof listingStart === "number" ? <>
                {directoryEmpty
                  ? (te ? NO_LISTINGS_LEAD_TE : NO_LISTINGS_LEAD_EN)
                  : (te
                    ? "విందు భోజనం • ఫోటోగ్రఫీ • వీడియోగ్రఫీ • అలంకరణలు • కళ్యాణ మండపం • టెంట్ హౌస్ • పండిత్ • జ్యువెలరీ • పెళ్లి దుస్తులు • మేకప్ • మెహందీ • డీజే/బ్యాండ్ • ఆహ్వానాలు • కార్లు • ప్లానర్స్ • కేక్ • బహుమతులు • హనీమూన్ — 18 వర్గాలు."
                    : "Catering • Photography • Videography • Decorations • Function Hall • Tent House • Pandit • Jewellery • Bridal Wear • Makeup • Mehendi • DJ/Band • Invitations • Cars • Planners • Cake • Gifts • Honeymoon — 18 categories.")}
                <br />
                {te ? <><b>ప్రమోషన్ కిట్ మరియు జాబితా ప్యాకేజీలు వేర్వేరు.</b> {typeof promoKitPrice === "number" ? `₹${promoKitPrice}` : promoKitPrice} ఒక రోజు పరిధి ఉన్న ప్రైవేట్ షేర్ కిట్ (అనుమతి తర్వాత 1 రోజు యాక్సెస్; జాబితా కాదు); డైరెక్టరీ జాబితా ప్యాకేజీ {typeof listingStart === "number" ? `₹${listingStart}` : listingStart} నుంచి. బయటి పోస్టింగ్ లేదా ఎంతమంది చూస్తారనే హామీ లేదు.</> : <><b>Promotion kits and listing packages are different.</b> The {typeof promoKitPrice === "number" ? `₹${promoKitPrice}` : promoKitPrice} one-day private share-ready kit includes access for one day after approval and is not a directory listing; directory-listing packages start at {typeof listingStart === "number" ? `₹${listingStart}` : listingStart}. External posting or reach is not guaranteed.</>}
              </> : <>{te ? "ప్యాకేజీ ధరలను నిర్ధారించలేకపోయాం. తాజా ధరలు, నిబంధనలు వచ్చిన తర్వాతే ఎంపిక చేసుకోండి. బయటి పోస్టింగ్ లేదా ఎంతమంది చూస్తారనే హామీ లేదు." : "Package prices could not be confirmed. Wait for current prices and terms before choosing. External posting and reach are not guaranteed."}</>}</>}
          actions={<><Link href="/vendors/register" className="rounded-full gold-gradient text-maroon px-4 py-2 text-xs font-bold">
                {te ? <><Store aria-hidden="true" className="mr-1 inline h-4 w-4" />మీ business ని add చెయ్యండి</> : <><Store aria-hidden="true" className="mr-1 inline h-4 w-4" />Add your business</>}
              </Link>
              <LocaleAnchor href="#packages" className="rounded-full bg-white/10 border border-white/25 px-4 py-2 text-xs font-bold">
                {te ? "ప్రకటన ప్యాకేజీలు" : "Ad packages"}
              </LocaleAnchor></>}
          footer={<div className="flex flex-wrap gap-2 text-[11px]">{!directoryEmpty && <><span className="mv-stage__chip">{cats.length ? (te ? `${cats.length} విభాగాలు` : `${cats.length} ${cats.length === 1 ? "category" : "categories"}`) : (te ? "కన్ఫర్మ్ అవ్వలేదు" : "Unconfirmed")}</span>
            <span className="mv-stage__chip">{typeof data?.total === "number" ? (te ? `${data.total} వెండర్లు నమోదు` : `${data.total} ${data.total === 1 ? "vendor" : "vendors"} listed`) : (te ? "వెండర్ల సంఖ్య కన్ఫర్మ్ అవ్వలేదు" : "Vendor count unconfirmed")}</span></>}
            <span className="mv-stage__chip">{te ? "చెల్లింపు‌తో చేసే జాబితా రివ్యూ, ఐడీ వెరిఫికేషన్ కాదు" : "Payment/listing review is not identity verification"}</span>
            <span className="mv-stage__chip">{te ? "రిక్వెస్ట్‌లు డాష్‌బోర్డ్‌లో నమోదవుతాయి" : "Enquiries are recorded in the dashboard"}</span></div>}
          className="mv-stage--plainfoot"
        />
      </section>

      <div className="max-w-7xl mx-auto px-4">
        {/* FILTERS — a rail of eighteen categories with nothing behind it is a directory
            advertising stock it does not have, so it waits for the first listing. */}
        {!directoryEmpty && <section className="mt-6 bg-white rounded-3xl border border-gold/30 card-shadow p-4">
          <div className="flex flex-wrap gap-2">
            <button type="button" aria-pressed={!cat} onClick={() => setCat("")}
              className={`px-3 py-1.5 rounded-full text-[12px] font-bold border ${!cat ? "maroon-gradient text-white border-transparent" : "border-maroon/20 text-maroon"}`}>
              {te ? "అన్నీ" : "All"}{typeof data?.total === "number" ? ` (${data.total})` : ""}
            </button>
            {cats.map((c) => (
              <button type="button" key={c.key} aria-pressed={cat === c.key} onClick={() => setCat(cat === c.key ? "" : c.key)}
                className={`px-3 py-1.5 rounded-full text-[12px] font-bold border ${cat === c.key ? "maroon-gradient text-white border-transparent" : "border-maroon/20 text-maroon"}`}>
                <VendorCategoryIcon slug={c.key} className="mr-1 inline h-3.5 w-3.5 align-[-0.15em]" />{categoryName(c)}{c.count ? ` · ${c.count}` : ""}
              </button>
            ))}
          </div>
          <div className="mt-3 grid md:grid-cols-2 gap-3">
            <input value={district} onChange={(e) => setDistrict(e.target.value)}
              placeholder={te ? "జిల్లా లేదా నగరం వెతకండి" : "Search by district or city"}
              className="input-mobile" aria-label={te ? "జిల్లా లేదా నగరం" : "District or city"} />
            <input value={q} onChange={(e) => setQ(e.target.value)}
              placeholder={te ? "వెతకండి (వ్యాపారం పేరు, సేవ, కీవర్డ్స్)" : "Search (business name, service, keywords)"}
              className="input-mobile" aria-label="Search vendors" />
          </div>
          {districts.length > 0 && (
            <div className="mt-2 flex flex-wrap gap-1.5">
              {visibleDistricts.map((d) => (
                <button type="button" key={d} onClick={() => setDistrict(d)}
                  className="px-2.5 py-1 rounded-full bg-maroon-soft text-maroon text-[11px] font-semibold"><MapPin aria-hidden="true" className="mr-1 inline h-3 w-3" />{d}</button>
              ))}
            </div>
          )}
        </section>}

        {packageState !== "ready" && <p role={packageState === "failed" ? "alert" : "status"} className="mt-4 rounded-xl border border-amber-300 bg-white p-4">{te ? "Package ధరలు ఇంకా కన్ఫర్మ్ అవ్వలేదు. పాత ధరగా అనుకోవద్దు." : "Package prices are not yet confirmed. Do not rely on a previous price."}</p>}
        {listError && <div role="alert" className="mt-4 rounded-xl border border-amber-300 bg-white p-4"><p>{te ? "Vendors కన్ఫర్మ్ చేయలేకపోయాం. ఇది ఖాళీ లిస్ట్ కాదు." : "Vendors could not be confirmed. This is not an empty result."}</p><button type="button" onClick={() => setAttempt(n => n + 1)} className="font-bold underline">{te ? "మళ్లీ ప్రయత్నించండి" : "Try again"}</button></div>}
        {/* DIRECTORY */}
        <section className="mt-6">
          {!directoryEmpty && <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-bold text-maroon text-lg min-w-0">
              {cat ? <><VendorCategoryIcon slug={cat} className="mr-1.5 inline h-5 w-5 align-[-0.2em]" />{cats.find((c) => c.key === cat) ? categoryName(cats.find((c) => c.key === cat)!) : cat.replace(/_/g, " ")}</> : te ? "అన్ని వెండర్లు" : "All vendors"}{listError ? (te ? " · కన్ఫర్మ్ అవ్వలేదు" : " · Unconfirmed") : ""}
            </h2>
            {loading && <span className="text-[11px] text-gray-500 shrink-0"><LoaderCircle aria-hidden="true" className="mr-1 inline h-3 w-3 animate-spin" />{duo("loading…", "లోడ్ అవుతోంది…")}</span>}
          </div>}

          {!loading && !listError && vendors.length === 0 && (
            <div className="mt-4 bg-white rounded-3xl border border-gold/30 p-6 text-center">
              <div className="text-4xl"><Search aria-hidden="true" className="mx-auto h-10 w-10" /></div>
              <div data-testid="vendors-empty-state" className="mt-2 font-bold text-maroon">{(cat || district || q.trim()) ? (te ? "ఈ ఎంపికకు వ్యాపారాలు దొరకలేదు" : "No vendors for this filter") : (te ? "ఇంకా వ్యాపారాలు నమోదు కాలేదు" : "No vendors listed yet")}</div>
              <div className="text-[12px] text-gray-600 mt-1 telugu">
                {te ? "మీ వ్యాపారాన్ని ఈ జాబితాలో చేర్చుకోండి. డబ్బు చెల్లిస్తే మీ వ్యాపారం ఈ జాబితాలో కనిపిస్తుంది, అంతే. చెల్లించినా మేము మీ వ్యాపారాన్ని వెరిఫై చేయము, మీ గుర్తింపును కూడా వెరిఫై చేయము." : "Paying places your business in this list. It does not verify your business or your identity."}
              </div>
              <Link href="/vendors/register" className="mt-3 inline-block gold-gradient text-maroon font-bold text-[12px] px-4 py-2.5 rounded-xl">
                <><Store aria-hidden="true" className="mr-1 inline h-4 w-4" />{Number.isFinite(fromPrice) ? (te ? `₹${fromPrice} నుంచి నమోదు చేయండి` : `Register from ₹${fromPrice}`) : (te ? "నమోదు చేయండి" : "Register your business")}</>
              </Link>
            </div>
          )}

          <div className="mt-3 grid md:grid-cols-2 lg:grid-cols-3 gap-4">
            {vendors.map((v) => {
              const category = te ? (v.category_te || v.category || "") : englishText(v.category_en, String(v.category || "Wedding service").replace(/_/g, " "));
              const city = te ? v.city : englishText(v.city);
              const districtName = te ? v.district : englishText(v.district);
              const about = te ? v.about : englishText(v.about, v.about ? "Description not available in English." : "");
              const priceRange = te ? v.price_range : englishText(v.price_range);
              const experience = te ? v.experience_years : englishText(v.experience_years);
              return (
              <div key={v.id} className="bg-white rounded-3xl border border-gold/30 card-shadow overflow-hidden flex flex-col">
                <div className="px-4 pt-4 flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <div className="flex items-center gap-1.5">
                      <VendorCategoryIcon slug={v.category} className="h-4 w-4 shrink-0 text-maroon" />
                      <h3 className="font-bold text-maroon text-[15px] truncate">{v.business_name}</h3>
                    </div>
                    <div className="text-[11px] text-gray-600 mt-0.5">{category}</div>
                    <div className="text-[11px] text-gray-500 mt-0.5">{[city, districtName && districtName !== city ? districtName : ""].filter(Boolean).length ? `${[city, districtName && districtName !== city ? districtName : ""].filter(Boolean).join(", ")}` : ""}</div>
                  </div>
                  <div className="text-right shrink-0">
                    {v.listing_details_reviewed && <div title={te ? "పంపిన listing వివరాలను staff రివ్యూ చేశారు; ఇది వ్యాపార ఐడీ, లైసెన్స్ లేదా సేవా నాణ్యతకు హామీ కాదు." : "Staff reviewed the submitted listing details; this does not certify business identity, licensing, or service quality."} className="text-[10px] font-bold text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-full px-2 py-0.5">✓ {te ? "Listing వివరాల రివ్యూ" : "Listing details reviewed"}</div>}
                    {v.package === "V_PREMIUM" && <div className="mt-1 text-[10px] font-bold text-maroon bg-gold/20 rounded-full px-2 py-0.5"><Crown aria-hidden="true" className="mr-1 inline h-3 w-3" />Premium</div>}
                  </div>
                </div>
                {about && <div className="px-4 mt-2 text-[12px] text-gray-700 line-clamp-3">{about}</div>}
                <div className="px-4 mt-2 flex flex-wrap gap-1.5 text-[11px]">
                  {priceRange && <span className="px-2 py-0.5 rounded-full bg-cream border border-gold/30 text-maroon font-semibold"><IndianRupee aria-hidden="true" className="mr-1 inline h-3 w-3" />{priceRange}</span>}
                  {experience && <span className="px-2 py-0.5 rounded-full bg-cream border border-gold/30"><Star aria-hidden="true" className="mr-1 inline h-3 w-3" />{experience} yrs</span>}
                </div>
                <div className="mt-auto px-4 py-3 flex flex-wrap gap-2">
                  {safeWhatsAppPhoneLink(te ? (v.whatsapp_link_te || v.whatsapp_link) : v.whatsapp_link_en) && (
                    <LocaleAnchor href={safeWhatsAppPhoneLink(te ? (v.whatsapp_link_te || v.whatsapp_link) : v.whatsapp_link_en)} target="_blank" rel="noopener noreferrer"
                      onClick={() => fetch(`/api/vendors/${v.id}/click?source=directory`, { method: "POST" }).catch(() => { })}
                      className="flex-1 text-center bg-green-600 text-white font-bold text-[12px] px-3 py-2.5 rounded-xl">
                      <MessageCircle aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" />WhatsApp
                    </LocaleAnchor>
                  )}
                  <Link data-testid="vendor-card-link" href={`/vendors/${v.id}`} className="flex-1 text-center border border-maroon/25 text-maroon font-bold text-[12px] px-3 py-2.5 rounded-xl">
                    Details / Enquiry
                  </Link>
                </div>
              </div>
              );
            })}
          </div>
        </section>

        {/* PACKAGES */}
        <section id="packages" className="mt-10">
          <h2 className="font-bold text-maroon text-xl"><IndianRupee aria-hidden="true" className="mr-1 inline h-3 w-3" /><Duo en="Promotion Kits & Listing Packages" te="ప్రచార సామగ్రి & జాబితా packages" /></h2>
          <p className="text-[12px] text-gray-600 mt-1 telugu">
            {(te ? pkgs?.headline_te : englishText(pkgs?.headline_en)) || (te
              ? "ప్రమోషన్ కిట్ మరియు జాబితా ప్యాకేజీ నిబంధనలు వేర్వేరు. బయటి పోస్టింగ్ లేదా ఎంతమంది చూస్తారనే హామీ లేదు."
              : "Promotion-kit and listing terms differ. External posting or reach is not guaranteed.")}
          </p>
          <div className="mt-4 grid md:grid-cols-2 lg:grid-cols-3 gap-4">
            {(pkgs?.packages || []).map((p: any) => (
              <div key={p.code} className="bg-white rounded-3xl border border-gold/30 p-4 card-shadow">
                <div className="font-bold text-maroon text-[15px]">{te ? (p.telugu || p.name) : englishText(p.name, p.code || "Package")}</div>
                <div className="mt-1 text-2xl font-extrabold text-maroon">
                  ₹{p.price} <span className="text-[12px] font-semibold text-gray-500">{p.code === "V_SINGLE_POST" ? (te ? "· 1 రోజు ప్రైవేట్ కిట్ యాక్సెస్" : "· 1-day private kit access") : p.code === "V_STATUS_BLAST" ? (te ? "· ఒక్కసారి kit" : "· one-time kit") : `/ ${p.days} days`}</span>
                </div>
                <ul className="mt-2 space-y-1 text-[11px] text-gray-700">
                  {packagePerks(p, te).map((x: string) => te ? x : englishText(x, "")).filter(Boolean).map((x: string) => <li key={x} className="flex items-start gap-1.5">{isLimitation(x) ? <TriangleAlert aria-hidden="true" className="mt-[3px] h-3.5 w-3.5 shrink-0 text-amber-700" /> : <Check aria-hidden="true" className="mt-[3px] h-3.5 w-3.5 shrink-0 text-emerald-600" />}<span>{x}</span></li>)}
                </ul>
                {(te ? p.best_for : englishText(p.best_for_en)) && <div className="mt-2 text-[11px] text-maroon bg-cream rounded-xl px-2 py-1"><Target aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" />{te ? p.best_for : englishText(p.best_for_en)}</div>}
                <Link href={`/vendors/register?package=${p.code}`}
                  className="mt-3 block text-center maroon-gradient text-white font-bold text-[12px] px-4 py-2.5 rounded-xl">
                  {te ? "ఈ ప్లాన్ తీసుకోండి" : "Take this plan"}
                </Link>
              </div>
            ))}
          </div>

          <div className="mt-4 grid md:grid-cols-2 gap-4">
            <div className="bg-white rounded-3xl border border-gold/30 p-4">
              <div className="font-bold text-maroon"><><Plus aria-hidden="true" className="mr-1 inline h-4 w-4" />{te ? "యాడ్-ఆన్లు (ప్యాకేజీతో కలిపి)" : "Add-ons (with package)"}</></div>
              <div className="mt-2 space-y-1 text-[12px]">
                {(pkgs?.addons || []).map((a: any) => (
                  <div key={a.code} className="flex flex-wrap items-center justify-between gap-1 border-b border-gray-100 py-1.5">
                    <span>{te ? a.name : englishText(a.name, "Add-on")}</span>
                    <span className="text-right"><b className="text-maroon">Reference ₹{a.price}</b><span className="block text-[10px] text-gray-500">{te ? "ఇప్పుడు online లో అందుబాటులో లేదు — చెల్లించవద్దు" : "Not currently available online — do not pay"}</span></span>
                  </div>
                ))}
              </div>
            </div>
            <div className="bg-white rounded-3xl border border-gold/30 p-4">
              <div className="font-bold text-maroon"><><RefreshCw aria-hidden="true" className="mr-1 inline h-4 w-4" />{te ? "ఎలా పని చేస్తుంది (5 steps)" : "How it works (5 steps)"}</></div>
              <ol className="mt-2 space-y-1 text-[12px] text-gray-700 list-decimal list-inside">
                {(te ? (pkgs?.how_it_works_telugu || []) : (pkgs?.how_it_works_en || []).map((step: string) => englishText(step)).filter(Boolean)).map((s: string, index: number) => <li key={`${index}-${s}`}>{s.replace(/^\d️⃣?\.?\s*/, "")}</li>)}
              </ol>
              <div className="mt-2 text-[11px] text-gray-700 bg-cream border border-gold/30 rounded-xl px-3 py-2">
                <><BarChart3 aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" />{te ? "సైట్‌లో నమోదైన చూపులు, క్లిక్‌లు, రిక్వెస్ట్‌లు డాష్‌బోర్డ్‌లో కనిపిస్తాయి. బయటి పరిధి లేదా డెలివరీ దీనితో నిర్ధారితం కాదు." : "Site-recorded impressions, clicks, and enquiries appear in the dashboard. This does not verify external reach or delivery."}</>
              </div>
            </div>
          </div>
        </section>

        {/* WHY */}
        <section className="mt-8 grid md:grid-cols-2 gap-4">
          <div className="bg-white rounded-3xl border border-gold/30 p-5">
            <h3 className="font-bold text-maroon"><><Target aria-hidden="true" className="mr-1 inline h-4 w-4" />{te ? "ఎందుకు మన వివాహ?" : "Why Mana Vivaha?"}</></h3>
            <ul className="mt-2 space-y-1 text-[12px] text-gray-700">
              {(te ? (pkgs?.why_telugu || []) : (pkgs?.why_en || []).map((item: string) => englishText(item)).filter(Boolean)).map((w: string, index: number) => <li key={`${index}-${w}`}>{w}</li>)}
            </ul>
          </div>
          <div className="bg-navy text-white rounded-3xl p-5">
            <h3 className="font-bold"><><Megaphone aria-hidden="true" className="mr-1 inline h-4 w-4" />{te ? "ప్రచార సామగ్రి & delivery" : "Promotion assets & delivery"}</></h3>
            <ul className="mt-2 space-y-1 text-[12px] opacity-90">
              <li>{te ? "• ప్రమోషన్ టెక్స్ట్/పోస్టర్ సాధనాలు పంచుకోవడానికి సామగ్రి తయారు చేస్తాయి; ఛానల్‌కు పోస్ట్ చేయవు." : "• Promo tools generate share-ready text/posters; they do not post to channels."}</li>
              <li>{te ? "• సైట్ ప్రకటన స్థలం ఉన్న ప్యాకేజీల్లో మాత్రమే; చూపులు లేదా ర్యాంకింగ్ హామీ కాదు." : "• Website ad-slot placement applies only to eligible packages; impressions or rank are not guaranteed."}</li>
              <li>{te ? "• రిక్వెస్ట్ ఫారమ్ వివరాలు వెండర్ డాష్‌బోర్డ్‌లో నమోదవుతాయి." : "• Enquiry form submissions are recorded in the vendor dashboard."}</li>
              <li>{te ? "• వెండర్ స్వయంగా నంబర్ ఇస్తేనే WhatsApp సంప్రదింపు కనిపిస్తుంది; నోటిఫికేషన్ ఏర్పాటు/డెలివరీ మీద ఆధారపడి ఉంటుంది." : "• A WhatsApp button appears only when the vendor provides that number; notifications depend on setup and delivery."}</li>
            </ul>
            <div className="mt-3 flex flex-wrap gap-2">
              <Link href="/vendors/register" className="gold-gradient text-maroon font-bold text-[12px] px-4 py-2.5 rounded-xl">
                <><Store aria-hidden="true" className="mr-1 inline h-4 w-4" />{te ? "ఇప్పుడే join అవ్వండి" : "Join now"}</>
              </Link>
              <button type="button" onClick={() => copy("https://manavivaha.in/vendors", "link")}
                className="bg-white/10 border border-white/25 font-bold text-[12px] px-4 py-2.5 rounded-xl">
                {copied === "link" ? "copied ✓" : <><Link2 aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" />link copy</>}
              </button>
            </div>
          </div>
        </section>

        <div className="mt-8 text-[11px] text-gray-500 text-center">
          {te ? <><TriangleAlert aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" />జాబితా/చెల్లింపు పరిశీలన మీ వ్యాపార గుర్తింపు, సేవా నాణ్యత లేదా భద్రతను వెరిఫై చేయదు. లావాదేవీకి ముందు వివరాలు, రాతపూర్వక నిబంధనలు స్వయంగా తనిఖీ చేయండి. సమస్య ఉంటే: <Link href="/safety" className="underline">/safety</Link></> : <><TriangleAlert aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" />Listing/payment review does not verify business identity, service quality, or safety. Check details and written terms before a transaction. Report concerns at <Link href="/safety" className="underline">/safety</Link>.</>}
        </div>
      </div>
    </div>
  );
}

import LocaleAnchor from "@/components/LocaleAnchor";
