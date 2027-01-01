"use client";
import { footerChannelLabels } from "@/lib/channel-status";

import { useEffect, useState } from "react";
import Link from "@/components/LocaleLink";
import { useLang } from "@/lib/lang";
import { useSession } from "@/lib/auth";
import { CHANNEL_STATS } from "@/lib/channels";
import { SITE_CONFIG } from "@/lib/site-config";
import { POLICY_SUPPORT_EMAIL, SUPPORT_ROUTE, SUPPORT_TICKET_ROUTE } from "@/lib/policy-facts";
import { footerSupportAddress } from "@/lib/footer-support";
import { legalFooterLines } from "@/lib/footer-legal";
import {
  RefreshCw, MapPin, Scale, Coffee, ScrollText, IdCard, CalendarDays,
  CheckCircle2, AlertTriangle, Heart, type LucideIcon,
} from "lucide-react";

/* The vendor link used to print a typed-in price. That figure is the one-day
   share kit, not a directory listing, and it goes stale the moment a package
   price changes, so it comes from the same public packages payload the vendor
   page uses - but in the BROWSER, not at build time.

   This footer is in the root layout, so a server read here ran once per
   prerendered route in the locale: a read that timed out at build time dropped
   the price out of every page's footer at once, and made two builds of one
   commit differ. The label is static and true whatever the catalogue says
   ("Vendor promo kits"); only the mutable number travels with the client. A
   failed read therefore leaves the label, which is the honest state, and no
   prerendered byte depends on backend availability. */
export default function SiteFooter({ buildYear }: { buildYear: number }) {
  // The configured address if one exists. The constant is empty until the owner
  // supplies a verified one, so this is null in today's build and the Help centre
  // stands alone; the moment an address is configured the mailbox renders beside it.
  const supportAddress = footerSupportAddress(SITE_CONFIG.supportEmail, POLICY_SUPPORT_EMAIL);
  const [kitPrice, setKitPrice] = useState<number | null>(null);
  const { lang } = useLang();
  /* The one-day share kit price, resolved in the browser. Nothing here reaches the
     prerendered HTML: the link reads "Vendor promo kits" in the bytes and the number is
     added when the payload arrives. The read is public, so no credentials and no cache
     of a member's data is involved; a failure leaves the label alone. */
  useEffect(() => {
    let alive = true;
    fetch("/api/vendors/packages")
      .then((r) => (r.ok ? r.json() : null))
      .then((data: { packages?: { code?: string; price?: number | string }[] } | null) => {
        if (!alive) return;
        const kit = (data?.packages || []).find((p) => p?.code === "V_SINGLE_POST");
        const price = Number(kit?.price);
        if (Number.isFinite(price) && price > 0) setKitPrice(price);
      })
      .catch(() => { /* the label stands on its own */ });
    return () => { alive = false; };
  }, []);
  const te = lang === "te";
  // A signed-in member is not a prospective registrant; their footer entry
  // points at the account page instead of "Register (FREE)".
  const { tsapId, ready } = useSession();
  const signedIn = ready && !!tsapId;
  /* THE YEAR IS NOT READ DURING RENDER. Reading the clock here made the client render
     a different value from the server-rendered HTML after 31 December, so on 1 January
     every page threw React error #418 and the served bytes carried the previous year
     for the rest of the year. The server passes the year it was built in
     (lib/build-year.ts), so the first client render matches the HTML exactly, and the
     effect below corrects it when the client's year has moved past the build.
     The residual, stated rather than hidden: the SERVED BYTES carry the build year, so
     a crawler or a no-JavaScript reader sees the previous year until the next deploy.
     suppressHydrationWarning is not a substitute: it silences the error and leaves the
     wrong year on the page. */
  const [year, setYear] = useState(buildYear);
  useEffect(() => {
    const current = new Date().getFullYear();
    if (current !== buildYear) setYear(current);
  }, [buildYear]);
  /* The support address is the same one the legal pages publish, so the footer
     always carries a human route: a deployment with no support env still shows
     the grievance/support inbox rather than nothing. */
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
  /* Column contents decided by measurement, 2026-12-18: 19 of the 26 internal
     destinations this footer used to carry are already in the header, and a
     footer that repeats the nav pays twice for the same links on every page.
     What is left here is what a visitor cannot reach from the header: the
     policy set, the events page, about, and the channel directory once. */
  const cols: { titleTe: string; titleEn: string; links: { href: string; teL: string; enL: string }[] }[] = [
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
      titleTe: "ఇంకా", titleEn: "More",
      links: [
        { href: "/events", teL: "పరిచయ వేదికలు, పెళ్లి సేవల ప్యాకేజీలు", enL: "Community Events & Bundles" },
        { href: "/about", teL: "మా గురించి", enL: "About Mana Vivaha" },
        { href: "/channels", teL: "రిజిస్టర్ అయిన ఛానళ్ల వివరాలు", enL: "Channels we list" },
        { href: "/vendors", teL: "పెళ్లి సేవల వ్యాపారులు (18 రకాలు)", enL: "Wedding Vendors (18 categories)" },
        { href: "/vendors/register",
          teL: kitPrice ? `వ్యాపారులకు ఒకరోజు ప్రచార కిట్ — ₹${kitPrice}` : "వ్యాపారులకు ప్రచార కిట్",
          enL: kitPrice ? `Vendor one-day promo kit — ₹${kitPrice}` : "Vendor promo kits" },
      ],
    },
  ];

  return (
    <footer className="mt-10 navy-gradient text-white no-print">
      <div className="max-w-7xl mx-auto px-4 py-10 grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-8 text-sm">
        {/* Brand — 💍 R13: kotha marriage logo + peru Telugu lo */}
        <div>
          <div className="flex items-center gap-2.5">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={SITE_CONFIG.logoImage} alt={te ? "మన వివాహ చిహ్నం" : "Mana Vivaha logo"} width={40} height={40}
              className="w-10 h-10 rounded-xl object-cover" />
            <div>
              <div className={te ? "brand-wordmark brand-wordmark-dark font-bold leading-none telugu text-[18px]" : "brand-wordmark brand-wordmark-dark font-bold leading-none text-[18px]"}>
                {te ? SITE_CONFIG.brandNameTe : "Mana Vivaha"}
              </div>
              <div className="text-[10px] opacity-70">{te ? SITE_CONFIG.brandNameTe : "Mana Vivaha"} • {te ? "తెలుగు వారి పవిత్ర మ్యాట్రిమోనీ" : "Telugu Authentic Matrimony"}</div>
            </div>
          </div>
          <div className="text-xs opacity-75 mt-3 telugu leading-relaxed">
            {te ? <>తెలంగాణ, ఆంధ్రప్రదేశ్ తెలుగు వివాహ పరిచయ వేదిక. మొదటి 3 ఆసక్తి రిక్వెస్ట్‌లు ఉచితం. ప్లాన్లు, ధరలు ధరల పేజీలో. ప్రాంతం, మతం, సమాజాల వారీగా విభజించిన {CHANNEL_STATS.total} ఛానళ్ల వివరాలు — అందులో {CHANNEL_STATS.by_tier.L3_CASTE} సమాజాల వారీగా.</>
                : <>TS + AP Telugu Matrimony. First 3 interest requests are free; plans and prices are on the pricing page. {CHANNEL_STATS.total} channel directory listings, split by region, religion and community — {CHANNEL_STATS.by_tier.L3_CASTE} of them community-wise.</>}
          </div>
          <div className="mt-4 flex flex-wrap gap-2 text-[11px]">
            <span className="px-2.5 py-1 rounded-full bg-white/10">{te ? `మొత్తం ${CHANNEL_STATS.total} ఛానళ్లు (${CHANNEL_STATS.by_tier.L3_CASTE} సమాజాల వారీగా)` : `${CHANNEL_STATS.total} channel listings (${CHANNEL_STATS.by_tier.L3_CASTE} community-wise)`}</span>
            <span className="px-2.5 py-1 rounded-full bg-white/10">{footerChannelLabels(te)}</span>
            <span className="px-2.5 py-1 rounded-full bg-white/10">{te ? "ఫోటో గోప్యత ఎంపికలు" : "Photo privacy settings"}</span>
          </div>
        </div>

        {cols.map((c) => (
          <div key={c.titleEn}>
            <div className="font-bold text-gold text-[13px] uppercase tracking-wide">{te ? c.titleTe : c.titleEn}</div>
            <div className="mt-3 space-y-2 text-xs">
              {c.links.map((l) => {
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
            <div className="flex items-start gap-1.5">
              <CheckCircle2 className="w-3.5 h-3.5 mt-0.5 shrink-0 text-emerald-400" strokeWidth={2.25} aria-hidden="true" />
              <span>{te
                ? "పాస్‌వర్డ్ రక్షణ, ప్రొఫైల్ రివ్యూ, ఫోటో గోప్యత — వివరాలు భద్రతా కేంద్రంలో."
                : "Password protection, profile review and photo privacy — the detail is in the Safety Center."}</span>
            </div>
            <Link href="/safety" className="inline-flex min-h-11 items-center py-1 underline underline-offset-2">
              {te ? "నమ్మకం, భద్రతా కేంద్రం" : "Trust & Safety Center"}
            </Link>
          </div>
          <div className="mt-4 text-xs opacity-75">
            <div>Telegram: {SITE_CONFIG.officialChannel} <span className="opacity-80">({te ? "సమాజ ఛానల్, సహాయం కోసం కాదు" : "community channel, not support"})</span></div>
            <div>{te ? "సైట్" : "Site"}: {SITE_CONFIG.domain}</div>
            {SITE_CONFIG.supportLink ? <div><LocaleAnchor href={SITE_CONFIG.supportLink} target="_blank" rel="noopener noreferrer" className="underline underline-offset-2">{te ? "WhatsAppలో హెల్ప్" : "WhatsApp support"}</LocaleAnchor></div> : null}
            {SITE_CONFIG.supportPhoneDisplay ? <div>{te ? "ఫోన్" : "Phone"}: <LocaleAnchor href={`tel:${SITE_CONFIG.supportPhoneDisplay.replace(/[^\d+]/g, "")}`} className="underline underline-offset-2">{SITE_CONFIG.supportPhoneDisplay}</LocaleAnchor></div> : null}
          </div>
        </div>
      </div>

      {/* Legal block (Consumer Protection (E-Commerce) Rules 2020 r.4(2) and
          r.4(4)): the entity, where it is, and a named route for complaints.
          Every field comes from deployment config and renders only when it is
          set — an empty legal name or grievance officer is a gap to fill, not
          something to invent here. */}
      <div className="max-w-7xl mx-auto px-4 pb-8 text-[11px] leading-relaxed opacity-80">
        <div className="font-bold text-gold text-[13px] uppercase tracking-wide mb-2">
          {te ? "ఎవరు నడుపుతున్నారు, ఫిర్యాదు ఎక్కడ" : "Who runs this, and where to complain"}
        </div>
        <div className="space-y-1">
          {legalFooterLines({
            legalName: SITE_CONFIG.legalName,
            location: SITE_CONFIG.owner.location,
            grievanceOfficer: SITE_CONFIG.legal.grievanceOfficer,
            contactNumber: SITE_CONFIG.legal.contactNumber,
          }).map((line) => (
            <div key={line.key}>{te ? line.te : line.en}: {line.value}</div>
          ))}
          <div>
            {te ? "ఫిర్యాదులు, సహాయం" : "Complaints and support"}:{" "}
            {/* This line said "tap Support on any page to raise a ticket", and nothing on any
                page was labelled Support: the control is an icon button whose accessible name is
                "Open help chat". A sentence that sends a visitor looking for a control that does
                not exist is the same defect wherever it sits, so the sentence now names the form
                it links and the link sits inside the sentence. */}
            <LocaleAnchor href={SUPPORT_TICKET_ROUTE} className="underline underline-offset-2">
              {te ? "ticket ఫారంలో మా team కి రాయండి." : "Write to our team in the ticket form."}
            </LocaleAnchor>
            {" · "}
            {/* Two routes, kept together on purpose. The mailbox is the written complaints
                route a reviewer looks for in a footer; the Help centre is a real door that
                opens a ticket. Neither replaces the other. The address renders only when one
                is configured and verified, because an empty mailto is a broken link and an
                unverified one is a promise that bounces. */}
            {supportAddress ? (
              <>
                <LocaleAnchor href={`mailto:${supportAddress}`} className="underline underline-offset-2">{supportAddress}</LocaleAnchor>
                {" · "}
              </>
            ) : null}
            <LocaleAnchor href={SUPPORT_ROUTE} className="underline underline-offset-2">{te ? "సహాయ కేంద్రం" : "Help centre"}</LocaleAnchor>
          </div>
        </div>
      </div>

      <div className="border-t border-white/10">
        <div className="max-w-7xl mx-auto px-4 py-4 flex flex-col md:flex-row items-center justify-between gap-2 text-[11px] opacity-70">
          <div className="inline-flex items-center gap-1">© {year} {te ? SITE_CONFIG.brandNameTe : "Mana Vivaha"}{SITE_CONFIG.legalName ? ` (${SITE_CONFIG.legalName})` : ""} • {te ? "తెలంగాణ, ఆంధ్రప్రదేశ్ కోసం ప్రేమతో" : "Made for TS/AP with"} <Heart className="w-3 h-3 inline text-rose-400" fill="currentColor" strokeWidth={0} aria-hidden="true" /></div>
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
