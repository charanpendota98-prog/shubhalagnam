"use client";

import { BarChart3, Check, CircleAlert, ClipboardCopy, KeyRound, ListChecks, LoaderCircle, Lock, Package, Smartphone, Store, Wallet } from "lucide-react";

import "@/components/partner-workspace.css";
import SceneStage from "@/components/SceneStage";

import { apiDisplayMessage, readApiJson, setVendorToken } from "@/lib/api";
/**
 * 🏪 VENDOR REGISTER — mee business ni మన వివాహ lo promote cheyyandi
 * ==================================================================
 * 18 categories (catering, photography, decorations, hall, pandit...) + ad packages ₹149 → ₹3999.
 * Registration requests a paid listing. External channel distribution is not included unless separately confirmed.
 */
import { useEffect, useState } from "react";
import Link from "@/components/LocaleLink";
import { useLang } from "@/lib/lang";
import { VendorCategoryIcon, hasVendorCategoryIcon } from "@/lib/vendor-category-icon";
import { isLimitation, packagePerks } from "@/lib/vendor-perks";
import { whatsappPhoneLink } from "@/lib/wa";

type Cat = { key: string; en: string; te: string; icon: string; kw: string };
type Pkg = { code: string; name: string; price: number; days: number; telugu: string; description_en?: string; perks: string[]; perks_te?: string[] };

const EMPTY = {
  business_name: "", owner_name: "", category: "", phone: "", whatsapp: "", city: "", district: "",
  state: "", service_areas: "", price_range: "", about: "", experience_years: "", photo_url: "",
  package: "V_STANDARD", source: "website",
};

export default function VendorRegisterPage() {
  const { lang } = useLang();
  const te = lang === "te";
  const englishText = (value: unknown, fallback = "") => apiDisplayMessage({ message_en: value }, false, fallback);
  const [cats, setCats] = useState<Cat[]>([]);
  const [pkgs, setPkgs] = useState<Pkg[]>([]);
  const [f, setF] = useState<any>({ ...EMPTY });
  const [busy, setBusy] = useState(false);
  const [errs, setErrs] = useState<string[]>([]);
  const [res, setRes] = useState<any>(null);
  const [copied, setCopied] = useState("");
  const [supportWhatsapp, setSupportWhatsapp] = useState("");

  useEffect(() => {
    fetch("/api/vendors/categories").then((r) => readApiJson(r)).then((d) => setCats(d.categories || [])).catch(() => { });
      fetch("/api/vendors/packages").then((r) => readApiJson(r)).then((d) => {
      setPkgs(d.packages || []);
      setSupportWhatsapp(typeof d.contact_whatsapp === "string" ? d.contact_whatsapp : "");
      const q = new URLSearchParams(window.location.search).get("package");
      if (q) setF((p: any) => ({ ...p, package: q.toUpperCase() }));

    }).catch(() => { });
  }, []);

  const set = (k: string, v: any) => setF((p: any) => ({ ...p, [k]: v }));

  const validate = () => {
    const e: string[] = [];
    if ((f.business_name || "").trim().length < 3) e.push(te ? "Business పేరు ఇవ్వండి (3+ అక్షరాలు)" : "Enter business name (3+ letters)");
    if (!f.category) e.push(te ? "మీ వర్గాన్ని ఎంచుకోండి" : "Select your category");
    if (!/^\d{10}$/.test((f.phone || "").replace(/\D/g, ""))) e.push(te ? "10 అంకెల ఫోన్ నంబర్ ఇవ్వండి" : "Enter a 10-digit mobile number");
    if (!f.city.trim()) e.push(te ? "నగరం/పట్టణం ఇవ్వండి" : "Enter city/town");
    if (!f.state) e.push(te ? "రాష్ట్రం ఎంచుకోండి" : "Select a state");
    if (!pkgs.some(p => p.code === f.package)) e.push(te ? "ప్యాకేజీని ఎంచుకోండి" : "Select a package");
    return e;
  };

  const submit = async () => {
    const e = validate();
    setErrs(e);
    if (e.length) { window.scrollTo({ top: 0, behavior: "smooth" }); return; }
    setBusy(true);
    try {
      const r = await fetch("/api/vendors/register", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...f, phone: f.phone.replace(/\D/g, ""), whatsapp: f.whatsapp.replace(/\D/g, "") }),
      });
      const d = await readApiJson(r);
      if (!r.ok || !d.success) {
        const rawMessages = te
          ? (d.problems || [d.message_telugu || "నమోదు విఫలమైంది. వివరాలను పరిశీలించి మళ్లీ ప్రయత్నించండి."])
          : (d.problems_en || [d.message_en || "Registration failed. Review the details and try again."]);
        const messages = (Array.isArray(rawMessages) ? rawMessages : [rawMessages])
          .map((message: unknown) => te ? String(message || "") : apiDisplayMessage({ message_en: message }, false, "Review this field and try again."))
          .filter(Boolean);
        setErrs(messages.length ? messages : [te ? "రిజిస్టర్ ఫెయిల్ అయింది. మళ్లీ ప్రయత్నించండి." : "Registration failed. Review the details and try again."]);
      }
      else {
        setRes(d);
        try {
          localStorage.setItem("tsap_vendor_id", String(d.vendor_id || d.vendor?.id || ""));
          if (d.vendor_token) setVendorToken(String(d.vendor_token));
        } catch { /* the access code remains available to copy below */ }
      }
    } catch {
      setErrs([te ? "సర్వర్ సమస్య — కొంచెం సేపటి తర్వాత మళ్లీ ప్రయత్నించండి" : "Server problem — retry after some time"]);
    } finally {
      setBusy(false);
    }
  };

  const selectedPkg = pkgs.find((p) => p.code === f.package);
  const supportWhatsappLink = whatsappPhoneLink(supportWhatsapp);
  const promoKit = pkgs.find((p) => p.code === "V_SINGLE_POST");
  const listingPrices = pkgs.filter((p) => !["V_SINGLE_POST", "V_STATUS_BLAST"].includes(p.code)).map((p) => p.price);
  const promoKitPrice = promoKit?.price ?? (te ? "కన్ఫర్మ్ అవ్వలేదు" : "unconfirmed");
  const listingStart = listingPrices.length ? Math.min(...listingPrices) : (te ? "కన్ఫర్మ్ అవ్వలేదు" : "unconfirmed");
  const copy = (t: string, k: string) => { navigator.clipboard?.writeText(t); setCopied(k); setTimeout(() => setCopied(""), 1500); };

  /* ---------------- SUCCESS ---------------- */
  if (res) {
    const v = res.vendor;
    const categoryLabelEn = englishText(cats.find((category) => category.key === v.category)?.en)
      || englishText(res.package?.category_en)
      || englishText(String(v.category || "").replace(/_/g, " ").replace(/\b\w/g, (letter: string) => letter.toUpperCase()), "Vendor");
    const isShareKitPackage = ["V_SINGLE_POST", "V_STATUS_BLAST"].includes(res.package?.code || f.package);
    const packageName = te ? res.package?.name : englishText(res.package?.name_en || res.package?.name, res.package?.code || "Selected package");
    const paymentSteps = te
      ? (res.steps_telugu || [])
      : (res.steps_en || []).map((step: string) => englishText(step)).filter(Boolean);
    return (
      <div className="mv-partner-workspace min-h-dvh bg-cream pb-20">
        <section className="relative isolate">
          <div className="max-w-6xl mx-auto px-4 pt-6">
            <SceneStage
              scene="vendors-nikah-hall"
              compact
              align="center"
              eyebrow="Mana Vivaha · Vendors"
              title={te ? "మీ వెండర్ రిక్వెస్ట్ అందింది!" : "Vendor request received!"}
              actions={
                <div className="inline-flex flex-wrap items-center gap-2 justify-center mv-stage__panel-row">
                  <span className="font-mono text-lg font-bold">{v.id}</span>
                  <button type="button" onClick={() => copy(v.id, "id")} className="text-[11px] font-bold gold-gradient text-maroon px-3 py-1.5 rounded-full">
                    {copied === "id" ? (te ? "కాపీ అయింది ✓" : "copied ✓") : "ID copy"}
                  </button>
                  <span className="text-[12px] opacity-90">{v.business_name} · {te ? v.category_te : categoryLabelEn}</span>
                </div>
              }
            />
          </div>
        </section>

        <div className="max-w-3xl mx-auto px-4 py-6 space-y-4">
          <div className="bg-white rounded-3xl border border-gold/30 p-5">
            <div className="flex items-center gap-2 font-bold text-maroon text-[15px]">
              {res.checkout_available
                ? <Wallet aria-hidden="true" className="h-4 w-4 shrink-0" />
                : <CircleAlert aria-hidden="true" className="h-4 w-4 shrink-0" />}
              <span>{res.checkout_available
                ? `Payment instructions — ₹${res.amount}`
                : (te ? "చెల్లింపు ఏర్పాటు కాలేదు — డబ్బు చెల్లించవద్దు" : "Checkout is not configured — do not pay yet")}</span>
            </div>
            <div className="text-[12px] text-gray-600 mt-1">
              {isShareKitPackage
                ? (te ? <>Package: <b>{res.package.name}</b> (₹{res.amount}). ఇది share-ready promotional material మాత్రమే; directory listing కాదు. Payment-reference మరియు business-details review తర్వాత private kit access నిర్ణయిస్తారు.</>
                  : <>Package: <b>{packageName}</b> (₹{res.amount}). This is a share-ready promotional-material package, not a directory listing. Private kit access follows payment-reference and business-details review.</>)
                : (te ? <>Package: <b>{res.package.name}</b> ({res.package.days} days). Payment reference review తర్వాత listing activation నిర్ణయిస్తారు; payment business లేదా identity ను verify చేయదు.</>
                  : <>Package: <b>{packageName}</b> ({res.package.days} days). Listing activation follows payment-reference review; payment does not verify the business or its identity.</>)}
            </div>
            <ol className="mt-3 space-y-1 text-[12px] text-gray-700 list-decimal list-inside">
              {paymentSteps.map((s: string, index: number) => <li key={`${index}-${s}`}>{s.replace(/^[\s\uFE0F\u20E3]*\d+[\uFE0F\u20E3]*[.)]?\s*/u, "")}</li>)}
            </ol>
            <div className="mt-3 flex flex-wrap gap-2">
              {res.phonepe_link && (
                <LocaleAnchor href={res.phonepe_link} className="gold-gradient text-maroon font-bold text-[12px] px-4 py-2.5 rounded-xl">
                  <Smartphone aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" />{te ? "PhonePe / UPI తో చెల్లించండి" : "Pay with PhonePe / UPI"}
                </LocaleAnchor>
              )}
              {res.checkout_available && <button type="button" onClick={() => copy(String(res.vendor_id), "ref")}
                className="border border-maroon/25 text-maroon font-bold text-[12px] px-4 py-2.5 rounded-xl">
                {copied === "ref" ? (te ? "కాపీ అయింది ✓" : "copied ✓") : <><ClipboardCopy aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" />{te ? "చెల్లింపు నోట్ కోసం ID కాపీ చేయండి" : "Copy ID for payment note"}</>}
              </button>}
            </div>
            {res.upi_id && <div className="mt-2 text-[12px] text-gray-600">UPI ID: <b>{res.upi_id}</b></div>}
          </div>

          <div className="bg-cream border border-gold/40 rounded-3xl p-5">
            <div className="flex items-center gap-2 font-bold text-maroon"><ListChecks aria-hidden="true" className="h-4 w-4 shrink-0" /><span>{te ? "Payment తర్వాత ఏం అవుతుంది?" : "What happens after payment?"}</span></div>
            <ol className="mt-2 space-y-1 text-[12px] text-gray-700 list-decimal list-inside">
              {isShareKitPackage ? <>
                <li>{te ? "చెల్లింపు రిఫరెన్స్ మరియు వ్యాపార వివరాల పరిశీలన తర్వాతే ప్రైవేట్ షేర్ కిట్ సిద్ధమవుతుంది." : "The private share kit becomes available only after payment-reference and business-details review."}</li>
                <li>{te ? "ఇందులో డైరెక్టరీ జాబితా, సైట్‌లో చోటు, లేదా బయటి ఛానెళ్లలో పోస్టింగ్ / రీచ్ హామీ ఉండదు." : "This package does not include a directory listing, website placement, or guaranteed external posting or reach."}</li>
                <li>{te ? "మీరు materials స్వయంగా రివ్యూ చేసి share చేయవచ్చు; పంపిణీ లేదా delivery ను ఈ site చేయదు." : "Review and share the materials yourself; this site does not distribute them or confirm delivery."}</li>
              </> : <>
                <li>{te ? "చెల్లింపు రిఫరెన్స్ రివ్యూ తర్వాత జాబితా ఆన్ అవుతుంది; ఇది వ్యాపారం / ఐడీ వెరిఫికేషన్ కాదు" : "Listing activation after payment-reference review; this is not business or identity verification"}</li>
                <li>{te ? "ప్రచారం టెక్స్ట్ / పోస్టర్ టూల్స్ షేర్ చేయడానికి సిద్ధమైన మెటీరియల్ తయారు చేస్తాయి; బయటి ఛానెళ్లకు ఆటోమేటిక్‌గా పోస్ట్ చేయవు." : "Promo text/poster tools provide share-ready material; there is no automatic external channel post."}</li>
                <li>{te ? "Website ఎంటర్ చేసిన impressions, clicks, enquiries మాత్రమే dashboard లో కనిపిస్తాయి." : "The dashboard shows impressions, clicks, and enquiries recorded by this site."}</li>
                <li>{te ? "చెల్లుబాటు అయిన WhatsApp నంబర్, డెలివరీ ఏర్పాటు ఉంటేనే WhatsApp నోటిఫికేషన్ పంపడానికి ప్రయత్నిస్తాం; డెలివరీ లేదా సమయం హామీ కాదు." : "A WhatsApp notification is attempted only with an explicitly supplied number and configured delivery; delivery and response time are not guaranteed."}</li>
              </>}
            </ol>
            <div className="mt-3 flex flex-wrap gap-2">
              <Link href={isShareKitPackage ? "/vendors/kit" : `/vendors/${v.id}`} className="maroon-gradient text-white font-bold text-[12px] px-4 py-2.5 rounded-xl">
                {isShareKitPackage
                  ? <><Package aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" />{te ? "ప్రైవేట్ ప్రచారం కిట్ (రివ్యూ తర్వాత)" : "Private promo kit (after review)"}</>
                  : <><BarChart3 aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" />{te ? "మీ వెండర్ పేజీ (డాష్‌బోర్డ్)" : "Your vendor page (dashboard)"}</>}
              </Link>
              <Link href="/vendors" className="border border-maroon/25 text-maroon font-bold text-[12px] px-4 py-2.5 rounded-xl">
                <Store aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" />Vendors directory
              </Link>
            </div>
          </div>
          {res.vendor_token && <div className="bg-white rounded-2xl border border-gold/30 p-4 text-[12px]">
            <div className="font-bold text-maroon"><Lock aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" />{te ? "యజమాని డ్యాష్‌బోర్డ్ యాక్సెస్" : "Owner dashboard access"}</div>
            <p className="mt-1 text-gray-600">{te ? "ప్రైవేట్ రిక్వెస్ట్‌లు చూడటానికి ఈ యాక్సెస్ కోడ్ అవసరం. ఇది ఈ బ్రౌజర్‌లో సేవ్ అయింది; మీ వ్యాపార యజమానితో మాత్రమే పంచుకోండి." : "This access code is required to view private enquiries. It was saved in this browser; share it only with the business owner."}</p>
            <button type="button" onClick={() => copy(String(res.vendor_token), "vendor-token")}
              className="mt-2 border border-maroon/25 text-maroon font-bold text-[12px] px-4 py-2.5 rounded-xl">
              {copied === "vendor-token" ? (te ? "కాపీ అయింది ✓" : "Copied ✓") : <><KeyRound aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" />{te ? "యాక్సెస్ కోడ్ కాపీ చేయండి" : "Copy access code"}</>}
            </button>
          </div>}
          {supportWhatsappLink && <div className="text-[11px] text-gray-500 text-center">
            <LocaleAnchor href={supportWhatsappLink} target="_blank" rel="noopener noreferrer" className="underline">
              {te ? "వెండర్ సహాయానికి WhatsApp చేయండి" : "Message vendor support on WhatsApp"}
            </LocaleAnchor>
          </div>}
        </div>
      </div>
    );
  }

  /* ---------------- FORM ---------------- */
  return (
    <div className="mv-partner-workspace min-h-dvh bg-cream pb-24">
      <section className="relative isolate">
        <div className="max-w-3xl mx-auto px-4 pt-4">
          <Link href="/vendors" className="text-[12px] font-bold text-maroon underline">← Vendors</Link>
        </div>
        <div className="max-w-6xl mx-auto px-4 mt-2">
          <SceneStage
            scene="vendors-nikah-hall"
            compact
            eyebrow="Mana Vivaha · Vendors"
            title={<><Store aria-hidden="true" className="mr-2 inline h-6 w-6 align-[-0.15em] text-amber-200" />{te ? "మీ వ్యాపారాన్ని మన వివాహ లో చేర్చండి" : "Add your business to Mana Vivaha"}</>}
            lead={<>{typeof promoKitPrice === "number" && typeof listingStart === "number" ? <>
            Catering, photography, decorations, hall, tent, pandit, jewellery, makeup, DJ, invitations, cars, planner —
            {te ? <>Package బట్టి deliverables, duration మారతాయి: {typeof promoKitPrice === "number" ? `₹${promoKitPrice}` : promoKitPrice} one-day private share-ready kit (approval తర్వాత 1 రోజు access; directory listing కాదు); directory-listing packages {typeof listingStart === "number" ? `₹${listingStart}` : listingStart} నుంచి. రిక్వెస్ట్‌లు డాష్‌బోర్డ్‌లో నమోదు అవుతాయి; WhatsApp notification మీ explicit WhatsApp number మరియు delivery setup మీద ఆధారపడి ఉంటుంది.</> : <>Deliverables and terms depend on the package: the {typeof promoKitPrice === "number" ? `₹${promoKitPrice}` : promoKitPrice} one-day private share-ready kit includes access for one day after approval and is not a directory listing; directory-listing packages start at {typeof listingStart === "number" ? `₹${listingStart}` : listingStart}. Enquiries are recorded in your dashboard; WhatsApp notifications require your explicitly supplied number and configured delivery.</>}
          </> : <>{te ? "Package ధరలు కన్ఫర్మ్ చేయలేకపోయాం. తాజా ధరలు, terms వచ్చిన తర్వాతే ఎంపిక చేసుకోండి. External posting లేదా reach హామీ లేదు." : "Package prices could not be confirmed. Wait for current prices and terms before choosing. External posting and reach are not guaranteed."}</>}</>}
            actions={<><span className="mv-stage__chip"><><Check aria-hidden="true" className="mr-1 inline h-3 w-3" />{te ? "రెండు నిమిషాల ఫారం" : "Two-minute form"}</></span>
            <span className="mv-stage__chip">{te ? "షేర్ చేయడానికి సిద్ధమైన ప్రచారం మెటీరియల్" : "Share-ready promo material"}</span>
            <span className="mv-stage__chip mv-stage__chip--gold">{te ? "రిక్వెస్ట్‌లు డాష్‌బోర్డ్‌లో" : "Enquiries in dashboard"}</span></>}
          />
        </div>
      </section>

      <div className="max-w-3xl mx-auto px-4 py-5 space-y-4">
        {errs.length > 0 && (
          <div role="alert" className="bg-rose-50 border border-rose-200 rounded-2xl px-4 py-3">
            <div className="font-bold text-rose-800 text-[13px]">{te ? "ఇవి సరిచెయ్యాలి:" : "Please fix these:"}</div>
            <ul className="mt-1 text-[12px] text-rose-700 list-disc list-inside">
              {errs.slice(0, 6).map((e) => <li key={e}>{e}</li>)}
            </ul>
          </div>
        )}

        {(cats.length === 0 || pkgs.length === 0) && <div role="status" className="rounded-xl border border-amber-300 bg-white p-4"><p>{te ? "Category మరియు package వివరాలు ఇంకా కన్ఫర్మ్ అవ్వలేదు. రిక్వెస్ట్ పంపలేరు." : "Category and package details are not yet confirmed. Submission is unavailable."}</p><button type="button" onClick={() => window.location.reload()} className="font-bold underline">{te ? "మళ్లీ ప్రయత్నించండి" : "Try again"}</button></div>}
        {/* CATEGORY */}
        <div className="bg-white rounded-3xl border border-gold/30 p-4">
          <label className="text-[13px] font-bold text-ink">1. {te ? "మీ category" : "Your category"} <span className="text-maroon">*</span></label>
          <div className="mt-2 grid grid-cols-2 sm:grid-cols-3 gap-2">
            {cats.map((c) => (
              <button key={c.key} type="button" aria-pressed={f.category === c.key} onClick={() => set("category", c.key)}
                className={`rounded-2xl border-2 p-2.5 text-left text-[12px] font-semibold ${f.category === c.key ? "border-maroon bg-maroon-soft" : "border-gold/30 bg-white"}`}>
                {hasVendorCategoryIcon(c.key) ? <VendorCategoryIcon slug={c.key} className="h-5 w-5 text-maroon" /> : null}
                <div className="text-maroon">{c.en}</div>
                {te && <div className="text-[10px] text-gray-500 telugu">{c.te}</div>}
              </button>
            ))}
          </div>
        </div>

        {/* BUSINESS */}
        <div className="bg-white rounded-3xl border border-gold/30 p-4 space-y-3">
          <div className="text-[13px] font-bold text-ink">2. Business details</div>
          <label className="block text-sm font-semibold text-gray-700"><span>Business name</span><input className="input-mobile" placeholder={te ? "ఎంటర్ చేసిన వ్యాపార పేరు *" : "Registered business name *"}
            value={f.business_name} onChange={(e) => set("business_name", e.target.value)} aria-label="Business name" /></label>
          <div className="grid sm:grid-cols-2 gap-3">
            <label className="block text-sm font-semibold text-gray-700"><span>Owner name</span><input className="input-mobile" placeholder={te ? "Owner పేరు" : "Owner name"} value={f.owner_name} onChange={(e) => set("owner_name", e.target.value)} aria-label="Owner name" /></label>
            <label className="block text-sm font-semibold text-gray-700"><span>Experience (years)</span><input className="input-mobile" placeholder="Experience (years)" value={f.experience_years} onChange={(e) => set("experience_years", e.target.value.replace(/\D/g, "").slice(0, 2))} inputMode="numeric" aria-label="Experience (years)" /></label>
          </div>
          <div className="grid sm:grid-cols-2 gap-3">
            <label className="block text-sm font-semibold text-gray-700"><span>{te ? "ఫోన్ నంబర్ * (10 అంకెలు)" : "Mobile number * (10 digits)"}</span><input className="input-mobile" placeholder="Mobile number * (10 digits)" value={f.phone}
              onChange={(e) => set("phone", e.target.value.replace(/\D/g, "").slice(0, 10))} inputMode="numeric" aria-label="Mobile number * (10 digits)" /></label>
            <label className="block text-sm font-semibold text-gray-700"><span>{te ? "వాట్సాప్ నంబర్" : "WhatsApp number"}</span><input className="input-mobile" placeholder={te ? "WhatsApp number (optional; ఖాళీగా ఉంటే button చూపదు)" : "WhatsApp number (optional; leave blank to hide WhatsApp button)"} value={f.whatsapp}
              onChange={(e) => set("whatsapp", e.target.value.replace(/\D/g, "").slice(0, 10))} inputMode="numeric" aria-label="WhatsApp number" /></label>
          </div>
          <div className="grid sm:grid-cols-3 gap-3">
            <label className="block text-sm font-semibold text-gray-700"><span>{te ? "నగరం / పట్టణం *" : "City / town *"}</span><input className="input-mobile" placeholder={te ? "నగరం / పట్టణం *" : "City / town *"} value={f.city} onChange={(e) => set("city", e.target.value)} aria-label="City / town *" /></label>
            <label className="block text-sm font-semibold text-gray-700"><span>{te ? "జిల్లా" : "District"}</span><input className="input-mobile" placeholder={te ? "జిల్లా" : "District"} value={f.district} onChange={(e) => set("district", e.target.value)} aria-label="District" /></label>
            <label className="block text-sm font-semibold text-gray-700"><span>{te ? "రాష్ట్రం" : "State"}</span>
            <select className="input-mobile" value={f.state} onChange={(e) => set("state", e.target.value)} aria-label="State">
              <option value="">{te ? "రాష్ట్రం ఎంచుకోండి" : "Select state"}</option>
              <option value="TS">{te ? "తెలంగాణ" : "Telangana"}</option>
              <option value="AP">{te ? "ఆంధ్రప్రదేశ్" : "Andhra Pradesh"}</option>
              <option value="KA">{te ? "కర్ణాటక" : "Karnataka"}</option>
              <option value="OTHER">{te ? "ఇతర" : "Other"}</option>
            </select></label>
          </div>
          <label className="block text-sm font-semibold text-gray-700"><span>{te ? "సేవలు అందించే ప్రాంతాలు" : "Service areas"}</span><input className="input-mobile" placeholder={te ? "సేవలు అందించే నగరాలు, జిల్లాలు ఎంటర్ చేయండి" : "List the cities and districts you serve"}
            value={f.service_areas} onChange={(e) => set("service_areas", e.target.value)} aria-label="Service areas" /></label>
          <label className="block text-sm font-semibold text-gray-700"><span>{te ? "ధరల పరిధి" : "Rate range"}</span><input className="input-mobile" placeholder={te ? "ధరల పరిధి మరియు ధర నిర్ణయించే పాలసీ" : "Describe your price range and pricing basis"}
            value={f.price_range} onChange={(e) => set("price_range", e.target.value)} aria-label="Rate range" /></label>
          <label className="block text-sm font-semibold text-gray-700"><span>{te ? "మీ సేవల గురించి" : "About your services"}</span><textarea className="input-mobile min-h-[90px]" placeholder={te ? "మీ సేవలు, అనుభవం గురించి సంక్షిప్తంగా రాయండి" : "Describe your services and experience"}
            value={f.about} onChange={(e) => set("about", e.target.value)} aria-label="About your services" /></label>
          <label className="block text-sm font-semibold text-gray-700"><span>Photo/logo URL</span><input className="input-mobile" placeholder={te ? "ఫోటో / లోగో URL (ఐచ్ఛికం)" : "Photo/logo URL (optional)"}
            value={f.photo_url} onChange={(e) => set("photo_url", e.target.value)} aria-label="Photo/logo URL" /></label>
        </div>

        {/* PACKAGE */}
        <div className="bg-white rounded-3xl border border-gold/30 p-4">
          <label className="text-[13px] font-bold text-ink">3. Ad package <span className="text-maroon">*</span></label>
          <div className="mt-2 space-y-2">
            {pkgs.map((p) => (
              <button key={p.code} type="button" aria-pressed={f.package === p.code} onClick={() => set("package", p.code)}
                className={`w-full text-left rounded-2xl border-2 p-3 ${f.package === p.code ? "border-maroon bg-maroon-soft" : "border-gold/30 bg-white"}`}>
                <div className="flex items-center justify-between">
                  <div className="font-bold text-maroon text-[13px]">{te ? p.name : englishText((p as any).name_en || p.name, p.code)}</div>
                  <div className="font-extrabold text-maroon">₹{p.price} <span className="text-[10px] font-semibold text-gray-500">{p.code === "V_SINGLE_POST" ? (te ? "· 1 రోజు ప్రైవేట్ కిట్" : "· 1-day private kit") : p.code === "V_STATUS_BLAST" ? (te ? "· ఒక్కసారి kit" : "· one-time kit") : `/ ${p.days}d`}</span></div>
                </div>
                <div className="text-[11px] text-gray-600 mt-0.5">{te ? p.telugu : englishText(p.description_en || p.perks?.[0], "Package details are available after selection.")}</div>
                <ul className="mt-1 grid sm:grid-cols-2 gap-x-3 text-[10px] text-gray-600">
                  {packagePerks(p, te).slice(0, 4).map((perk) => te ? perk : englishText(perk, "")).filter(Boolean).map((perk) => <li key={perk} className="flex items-start gap-1">{isLimitation(perk) ? <CircleAlert aria-hidden="true" className="mt-0.5 h-3 w-3 shrink-0 text-amber-700" /> : <Check aria-hidden="true" className="mt-0.5 h-3 w-3 shrink-0 text-emerald-600" />}{perk}</li>)}
                </ul>
              </button>
            ))}
          </div>
          {selectedPkg && (
            <div className="mt-2 text-[11px] text-emerald-800 bg-emerald-50 border border-emerald-200 rounded-xl px-3 py-2">
{te ? <>ఎంపిక: <b>{selectedPkg.name}</b> — ₹{selectedPkg.price}{selectedPkg.code === "V_SINGLE_POST" ? " · 1 రోజు ప్రైవేట్ కిట్ యాక్సెస్" : selectedPkg.code === "V_STATUS_BLAST" ? " · one-time share kit" : ` / ${selectedPkg.days} days`}. పరిశీలన తర్వాత ప్యాకేజీ యాక్సెస్/యాక్టివేషన్ నిర్ణయం; బయటి పోస్టింగ్ లేదా ఎంతమంది చూస్తారనే హామీ లేదు.</> : <>Selected: <b>{englishText((selectedPkg as any).name_en || selectedPkg.name, selectedPkg.code)}</b> — ₹{selectedPkg.price}{selectedPkg.code === "V_SINGLE_POST" ? " · 1-day private kit access" : selectedPkg.code === "V_STATUS_BLAST" ? " · one-time share kit" : ` / ${selectedPkg.days} days`}. Package access or listing activation follows review; external posting or reach is not guaranteed.</>}
            </div>
          )}
        </div>

        <div className="bg-cream border border-gold/40 rounded-2xl px-4 py-3 text-[11px] text-gray-700">
{te ? <><Lock aria-hidden="true" className="mr-1 inline h-3 w-3" />మీరు ఇచ్చిన వ్యాపార ఫోన్ జాబితాలో కాల్ సంప్రదింపుగా కనిపించవచ్చు. WhatsApp బటన్ కోసం వేరే WhatsApp నంబర్ ఇవ్వండి; అది ఖాళీగా ఉంటే బటన్ ఉండదు. రిక్వెస్ట్లోని సంప్రదింపు వివరాలు ఎంపిక చేసిన వెండర్‌కు, అవసరమైన సైట్ నిర్వహణ కోసం పంపబడవచ్చు. నిబంధనలు: manavivaha.in/terms</> : <><Lock aria-hidden="true" className="mr-1 inline h-3 w-3" />The supplied business phone may appear as a call contact. Provide a separate WhatsApp number for a WhatsApp button; if blank, no button is shown. Contact details from an enquiry are sent to the selected vendor and may be processed for site operations. Terms: manavivaha.in/terms</>}
        </div>

        <button type="button" onClick={submit} disabled={busy || !selectedPkg || cats.length === 0}
          className="w-full maroon-gradient text-white font-bold text-[15px] py-4 rounded-2xl disabled:opacity-60">
          {busy ? <><LoaderCircle aria-hidden="true" className="mr-1 inline h-4 w-4 animate-spin" />{te ? "Submit అవుతుంది…" : "Submitting…"}</> : <><Store aria-hidden="true" className="mr-1 inline h-4 w-4" />{te ? "వెండర్ రిక్వెస్ట్ పంపండి" : "Send vendor request"}</>}
        </button>
      </div>
    </div>
  );
}

import LocaleAnchor from "@/components/LocaleAnchor";
