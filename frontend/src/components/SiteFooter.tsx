"use client";
import { useVendorDiscovery } from "@/components/VendorDiscovery";
import { useEffect, useState } from "react";
import Link from "@/components/LocaleLink";
import { useLang } from "@/lib/lang";
import { useSession } from "@/lib/auth";
import { CHANNEL_STATS } from "@/lib/channels";
import { SITE_CONFIG } from "@/lib/site-config";
import { POLICY_SUPPORT_EMAIL } from "@/lib/policy-facts";
import {
  RefreshCw, MapPin, Scale, Coffee, ScrollText, IdCard, CalendarDays,
  CheckCircle2, AlertTriangle, Heart, type LucideIcon,
} from "lucide-react";

/* The vendor link used to print a typed-in price. That figure is the one-day
   share kit, not a directory listing, and it goes stale the moment a package
   price changes, so it is read from the same public packages payload the vendor
   page uses. Cached per session; a failed read shows the link without a price
   rather than a guess. */
let shareKitPricePromise: Promise<number | null> | null = null;
function loadShareKitPrice(): Promise<number | null> {
  if (!shareKitPricePromise) {
    shareKitPricePromise = fetch("/api/vendors/packages", { cache: "no-store" })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        const kit = (d?.packages || []).find((p: { code?: string }) => p?.code === "V_SINGLE_POST");
        const price = Number(kit?.price);
        return Number.isFinite(price) && price > 0 ? price : null;
      })
      .catch(() => { shareKitPricePromise = null; return null; });
  }
  return shareKitPricePromise;
}

export default function SiteFooter() {
  const showVendorDirectory = useVendorDiscovery();
  const { lang } = useLang();
  const te = lang === "te";
  // A signed-in member is not a prospective registrant; their footer entry
  // points at the account page instead of "Register (FREE)".
  const { tsapId, ready } = useSession();
  const signedIn = ready && !!tsapId;
  const [shareKitPrice, setShareKitPrice] = useState<number | null>(null);
  useEffect(() => {
    let live = true;
    loadShareKitPrice().then((price) => { if (live) setShareKitPrice(price); });
    return () => { live = false; };
  }, []);
  const year = new Date().getFullYear();
  /* The support address is the same one the legal pages publish, so the footer
     always carries a human route: a deployment with no support env still shows
     the grievance/support inbox rather than nothing. */
  const supportEmail = SITE_CONFIG.supportEmail || POLICY_SUPPORT_EMAIL;
  /* ADVANCED-PASS 1 — same href-keyed icon language as SiteHeader/StickyCTA
     (design-system consistency); emoji were baked straight into the link
     label strings here, which looked inconsistent once the header switched
     to vector icons. */
  const linkIcon: Record<string, LucideIcon> = {
    "/second-marriage": RefreshCw,
    "/districts": MapPin,
    "/compare": Scale,
    "/pelli-choopulu": Coffee,
    "/lagna-patrika": ScrollText,
    "/biodata": IdCard,
    "/muhurtham": CalendarDays,
  };
  const cols: { titleTe: string; titleEn: string; links: { href: string; teL: string; enL: string }[] }[] = [
    {
      titleTe: "చూడండి", titleEn: "Explore",
      links: [
        signedIn
          ? { href: "/me", teL: "నా ఖాతా, ప్రొఫైల్", enL: "My account & profile" }
          : { href: "/register", teL: "ఉచితంగా రిజిస్టర్ చేసుకోండి", enL: "Register (FREE)" },
        { href: "/matches", teL: "సంబంధాలు, వడపోతలు", enL: "Matches & Filters" },
        { href: "/second-marriage", teL: "పునర్వివాహం", enL: "Second Marriage (Remarriage)" },
        { href: "/districts", teL: "జిల్లాల వారీగా సంబంధాలు (తెలంగాణ/ఆంధ్రప్రదేశ్)", enL: "TS & AP Districts Hub" },
        { href: "/compare", teL: "సంబంధాల పోలిక స్టూడియో", enL: "Profile Compare Studio" },
        { href: "/pelli-choopulu", teL: "పెళ్లి చూపుల గైడ్", enL: "Pelli Choopulu Guide" },
        { href: "/lagna-patrika", teL: "శుభ లగ్న పత్రిక స్టూడియో", enL: "Lagna Patrika Studio" },
        { href: "/biodata", teL: "బయోడేటా తయారు చేసుకోండి", enL: "Biodata Studio" },
        { href: "/muhurtham", teL: "వివాహ ముహూర్తాలు 2026-27", enL: "Vivaha Muhurthams 2026-27" },
        { href: "/castes", teL: "సమాజాల వారీగా", enL: "Community directory" },
        { href: "/channels", teL: `${CHANNEL_STATS.total} ఛానళ్ల వివరాలు`, enL: `${CHANNEL_STATS.total} channel directory listings` },
        { href: "/stories", teL: "విజయ గాథలు", enL: "Success stories" },
        { href: "/events", teL: "పరిచయ వేదికలు, పెళ్లి సేవల ప్యాకేజీలు", enL: "Community Events & Bundles" },
        { href: "/safety", teL: "నమ్మకం, భద్రత సమాచారం", enL: "Trust & Safety Center" },
      ],
    },

    {
      titleTe: "ధరలు, విధానాలు", titleEn: "Pricing & Policies",
      links: [
        { href: "/pricing", teL: "ధరలు, ప్లాన్లు", enL: "Pricing & plans" },
        { href: "/refund", teL: "వాపసు, రద్దు నిబంధనలు", enL: "Refund & Cancellation" },
        { href: "/terms", teL: "సేవా నియమాలు", enL: "Terms of Use" },
        { href: "/privacy", teL: "గోప్యతా విధానం", enL: "Privacy Policy" },
        { href: "/status", teL: "సేవల ప్రస్తుత స్టేటస్", enL: "System Status" },
      ],
    },
    {
      titleTe: "సంపాదించండి", titleEn: "Earn",
      links: [
        { href: "/referral", teL: "స్నేహితుల పరిచయ పథకం, నిబంధనలు", enL: "Referral Program & Terms" },
        { href: "/referral/register", teL: "పరిచయ పథకంలో చేరండి", enL: "Become a Referrer" },
        { href: "/bureau", teL: "పెళ్లి సంబంధాల బ్యూరోలు, మధ్యవర్తులు", enL: "Bureau / Broker B2B" },
        { href: "/vendors", teL: "పెళ్లి సేవల వ్యాపారులు (18 రకాలు)", enL: "Wedding Vendors (18 categories)" },
        { href: "/vendors/register",
          teL: shareKitPrice ? `వ్యాపారులకు ఒకరోజు ప్రచార kit — ₹${shareKitPrice}` : "వ్యాపారులకు ప్రచార kit",
          enL: shareKitPrice ? `Vendor one-day promo kit — ₹${shareKitPrice}` : "Vendor promo kits" },
      ],
    },
  ];

  return (
    <footer className="mt-10 navy-gradient text-white no-print">
      <div className="max-w-7xl mx-auto px-4 py-10 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-8 text-sm">
        {/* Brand — 💍 R13: kotha marriage logo + peru Telugu lo */}
        <div>
          <div className="flex items-center gap-2.5">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={SITE_CONFIG.logoImage} alt={te ? "మన వివాహ చిహ్నం" : "Mana Vivaha logo"} width={40} height={40}
              className="w-10 h-10 rounded-xl object-cover" />
            <div>
              <div className="brand-wordmark brand-wordmark-dark font-bold leading-none telugu text-[18px]">మన వివాహ</div>
              <div className="text-[10px] opacity-70">మన వివాహ • {te ? "తెలుగు వారి పవిత్ర మ్యాట్రిమోనీ" : "Telugu Authentic Matrimony"}</div>
            </div>
          </div>
          <div className="text-xs opacity-75 mt-3 telugu leading-relaxed">
            {te ? <>తెలంగాణ, ఆంధ్రప్రదేశ్ తెలుగు వివాహ పరిచయ వేదిక. మొదటి 3 ఆసక్తి రిక్వెస్ట్‌లు ఉచితం. ప్లాన్లు, ధరలు ధరల పేజీలో. ప్రాంతం, మతం, సమాజాల వారీగా విభజించిన {CHANNEL_STATS.total} ఛానళ్ల వివరాలు — అందులో {CHANNEL_STATS.by_tier.L3_CASTE} సమాజాల వారీగా.</>
                : <>TS + AP Telugu Matrimony. First 3 interest requests are free; plans and prices are on the pricing page. {CHANNEL_STATS.total} channel directory listings, split by region, religion and community — {CHANNEL_STATS.by_tier.L3_CASTE} of them community-wise.</>}
          </div>
          <div className="mt-4 flex flex-wrap gap-2 text-[11px]">
            <span className="px-2.5 py-1 rounded-full bg-white/10">{te ? `మొత్తం ${CHANNEL_STATS.total} ఛానళ్లు (${CHANNEL_STATS.by_tier.L3_CASTE} సమాజాల వారీగా)` : `${CHANNEL_STATS.total} channel listings (${CHANNEL_STATS.by_tier.L3_CASTE} community-wise)`}</span>
            <span className="px-2.5 py-1 rounded-full bg-white/10">{te ? "Telegram, అమల్లో ఉన్న WhatsApp సేవలు" : "Telegram + configured WhatsApp"}</span>
            <span className="px-2.5 py-1 rounded-full bg-white/10">{te ? "ఫోటో గోప్యత ఎంపికలు" : "Photo privacy settings"}</span>
          </div>
        </div>

        {cols.map((c) => (
          <div key={c.titleEn}>
            <div className="font-bold text-gold text-[13px] uppercase tracking-wide">{te ? c.titleTe : c.titleEn}</div>
            <div className="mt-3 space-y-2 text-xs">
              {c.links.filter((item) => item.href !== "/vendors" || showVendorDirectory).map((l) => {
                const Icon = linkIcon[l.href];
                return (
                  <div key={l.href}>
                    <Link href={l.href} className="inline-flex min-h-11 items-center gap-1.5 py-1 opacity-75 transition hover:text-gold hover:opacity-100">
                      {Icon && <Icon className="w-3.5 h-3.5 shrink-0" strokeWidth={2.25} aria-hidden="true" />}
                      {te ? l.teL : l.enL}
                    </Link>
                  </div>
                );
              })}
            </div>
          </div>
        ))}

        {/* Trust + contact */}
        <div>
          <div className="font-bold text-gold text-[13px] uppercase tracking-wide">
            {te ? "నమ్మకం, సెక్యూరిటీ" : "Trust & Safety"}
          </div>
          <div className="mt-3 space-y-2 text-xs opacity-85">
            {[
              te ? "పాస్‌వర్డ్‌తో ఖాతా యాక్సెస్" : "Password-protected account access",
              te ? "పబ్లిక్ ఆమోదానికి ముందు ప్రొఫైల్ రివ్యూ" : "Profile review before public approval",
              te ? "మీ ఫోటో ఎవరికి కనిపించాలో ఎంచుకోవచ్చు. తయారైన కార్డులపై వాటర్‌మార్క్ ఉండవచ్చు" : "Optional photo privacy settings • generated cards may carry a watermark",
              te ? "అవతలి వ్యక్తి అక్సెప్ట్ చేసాకే మీ ఖాతా‌లో ఆ రిక్వెస్ట్ వద్ద సంప్రదింపు వివరాలు కనిపిస్తాయి. మెసేజ్ ఖచ్చితంగా చేరుతుందని హామీ లేదు" : "Contact details show in your account only after the other person accepts. Message delivery is not guaranteed",
              te ? "అనుమానాస్పద ప్రొఫైల్‌పై ఫిర్యాదు చేయండి" : "Report suspicious profiles",
            ].map((txt) => (
              <div key={txt} className="flex items-start gap-1.5">
                <CheckCircle2 className="w-3.5 h-3.5 mt-0.5 shrink-0 text-emerald-400" strokeWidth={2.25} aria-hidden="true" />
                <span>{txt}</span>
              </div>
            ))}
          </div>
          <div className="mt-4 text-xs opacity-75">
            <div><Link href="/about" className="inline-flex min-h-11 items-center py-1 underline underline-offset-2">{te ? "మా గురించి" : "About Mana Vivaha"}</Link></div>
            <div><Link href="/channels" className="inline-flex min-h-11 items-center py-1 underline underline-offset-2">{te ? "రిజిస్టర్ అయిన ఛానళ్ల వివరాలు" : "Channels we list"}</Link></div>
            <div>Telegram: {SITE_CONFIG.officialChannel} <span className="opacity-80">({te ? "సమాజ ఛానెల్, సహాయం కోసం కాదు" : "community channel, not support"})</span></div>
            <div>{te ? "సైట్" : "Site"}: {SITE_CONFIG.domain}</div>
            <div>{te ? "సహాయ ఇమెయిల్" : "Support email"}: <LocaleAnchor href={`mailto:${supportEmail}`} className="underline underline-offset-2">{supportEmail}</LocaleAnchor></div>
            {SITE_CONFIG.supportLink ? <div><LocaleAnchor href={SITE_CONFIG.supportLink} target="_blank" rel="noopener noreferrer" className="underline underline-offset-2">{te ? "WhatsAppలో హెల్ప్" : "WhatsApp support"}</LocaleAnchor></div> : null}
            {SITE_CONFIG.supportPhoneDisplay ? <div>{te ? "ఫోన్" : "Phone"}: <LocaleAnchor href={`tel:${SITE_CONFIG.supportPhoneDisplay.replace(/[^\d+]/g, "")}`} className="underline underline-offset-2">{SITE_CONFIG.supportPhoneDisplay}</LocaleAnchor></div> : null}
          </div>
        </div>
      </div>

      <div className="border-t border-white/10">
        <div className="max-w-7xl mx-auto px-4 py-4 flex flex-col md:flex-row items-center justify-between gap-2 text-[11px] opacity-70">
          <div className="inline-flex items-center gap-1">© {year} {SITE_CONFIG.brandName}{SITE_CONFIG.legalName ? ` (${SITE_CONFIG.legalName})` : ""} • {te ? "తెలంగాణ, ఆంధ్రప్రదేశ్ కోసం ప్రేమతో" : "Made for TS/AP with"} <Heart className="w-3 h-3 inline text-rose-400" fill="currentColor" strokeWidth={0} aria-hidden="true" /></div>
          <div className="inline-flex items-center gap-1.5 text-center md:text-right">
            <AlertTriangle className="w-3.5 h-3.5 shrink-0 text-amber-400" strokeWidth={2.25} aria-hidden="true" />
            {te ? "ముందుగా డబ్బు అడిగితే జాగ్రత్త. వివరాలు కన్ఫర్మ్ చేయండి. అనుమానంగా ఉంటే ఫిర్యాదు చేయండి." : "Report advance-money demands immediately — beware of fraud!"}
          </div>
        </div>
      </div>
    </footer>
  );
}

import LocaleAnchor from "@/components/LocaleAnchor";
