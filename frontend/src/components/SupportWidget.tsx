"use client";


import { useEffect, useRef } from "react";
import { useLang } from "@/lib/lang";
import { SITE_CONFIG } from "@/lib/site-config";
import { WhatsAppIcon } from "@/components/BrandIcons";
import { whatsappPhoneLink } from "@/lib/wa";

/** Persistent link to support contact options. */
export default function SupportWidget() {
  const pathname = useBasePathname() || "/";
  const { lang } = useLang();
  const te = lang === "te";
  const waNumber = SITE_CONFIG.supportWhatsapp;
  const message = te
    ? `నమస్తే మన వివాహ టీమ్, నాకు సహాయం కావాలి. నేను చూస్తున్న పేజీ: ${pathname}`
    : `Hello Mana Vivaha team, I need help. Page: ${pathname}`;
  const whatsappUrl = waNumber ? whatsappPhoneLink(waNumber, message) : null;
  // A direct support button is shown only when an administrator has supplied
  // a WhatsApp destination. Never disguise a safety page as WhatsApp support.
  if (!whatsappUrl) return null;
  const label = te ? "WhatsApp హెల్ప్" : "WhatsApp Support";
  const subtitle = te ? "మెసేజ్ పంపడానికి WhatsApp తెరవండి" : "Open WhatsApp to start a message";
  const ariaNote = `${label}; ${te ? "బయటి WhatsApp లింక్ తెరుస్తుంది" : "opens an external WhatsApp link"}`;
  const title = te ? "WhatsApp తెరుస్తుంది; బయటి సేవ లభ్యతను ఈ సైట్ కన్ఫర్మ్ చేయదు" : "Opens WhatsApp; this site does not verify external service availability";

  /* The desktop pill is a fixed layer with no reserve of its own, and at 1024 on
     /privacy in Telugu it was painting over the last of the policy text. It
     publishes the strip it occupies so the footer can reserve it, the same
     contract the tab bar keeps with --bottom-nav-h and the launcher with
     --help-pill-reserve. Measured height plus the 1.25rem gap it floats by. */
  const pillRef = useRef<HTMLElement | null>(null);
  useEffect(() => {
    const el = pillRef.current;
    const root = document.documentElement;
    if (!el) return;
    const apply = () => {
      const h = el.getBoundingClientRect().height;
      if (h > 0) root.style.setProperty("--support-widget-reserve", `${Math.ceil(h + 20)}px`);
      else root.style.removeProperty("--support-widget-reserve");
    };
    apply();
    const observer = typeof ResizeObserver === "function" ? new ResizeObserver(apply) : null;
    observer?.observe(el);
    window.addEventListener("resize", apply);
    return () => {
      observer?.disconnect();
      window.removeEventListener("resize", apply);
      root.style.removeProperty("--support-widget-reserve");
    };
  }, [pathname]);

  const pillBody = (
    <>
      <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-white/15" aria-hidden="true">
        <WhatsAppIcon className="h-5 w-5" mono />
      </span>
      {/* Below 1440 the labelled pill is wider than the gutter the reading column
          leaves: 236px against 144px at 1024, so it ate 112px of the policy text on
          /privacy and 1,205 px2 of a profile card on /matches at 1280. The mark
          alone clears the gutter at every width. The accessible name does not
          change - it lives on the anchor's aria-label - so an icon-only control
          still announces "WhatsApp help"; the visible text is the only thing that
          goes. */}
      <span className="hidden text-left leading-tight min-[1440px]:block">
        <span className="block text-xs font-black">{label}</span>
        <span className="block text-[9px] font-medium text-white/85">{subtitle}</span>
      </span>
    </>
  );

  return (
    <>
      {/* Mobile: in-flow support strip. Sits in normal page flow above the
          footer, so it can never cover page content behind a floating layer. */}
      <div className="no-print border-t border-[#128C4A]/15 bg-gradient-to-r from-[#eefbf3] via-[#e2f7ea] to-[#eefbf3] px-4 py-3.5 lg:hidden">
        <LocaleAnchor
          href={whatsappUrl}
          target="_blank"
          rel="noopener noreferrer"
          aria-label={ariaNote}
          title={title}
          className="focus-brand mx-auto flex min-h-12 max-w-md items-center justify-center gap-2.5 rounded-full border border-white/70 bg-gradient-to-r from-[#128C4A] via-[#20bd5a] to-[#0b7d46] px-4 py-2 text-white shadow-[0_10px_30px_rgba(18,140,74,.28)] transition active:scale-[.98]"
        >
          {pillBody}
        </LocaleAnchor>
      </div>
      {/* Desktop: floating pill (screens are wide enough that it does not
          sit on top of reading columns). */}
      <aside ref={pillRef} className="fixed bottom-5 right-5 z-50 no-print hidden lg:block" aria-label={label}>
        <LocaleAnchor
          href={whatsappUrl}
          target="_blank"
          rel="noopener noreferrer"
          aria-label={ariaNote}
          title={title}
          className="focus-brand group inline-flex min-h-12 items-center justify-center gap-2.5 rounded-full border border-white/70 bg-gradient-to-r from-[#128C4A] via-[#20bd5a] to-[#0b7d46] px-4 py-2 text-white shadow-[0_10px_30px_rgba(18,140,74,.32)] transition hover:-translate-y-0.5 hover:brightness-105 hover:shadow-[0_14px_34px_rgba(18,140,74,.42)] active:translate-y-0 active:scale-[.98]"
        >
          {pillBody}
        </LocaleAnchor>
      </aside>
    </>
  );
}

import {useBasePathname} from "@/lib/locale-navigation";

import LocaleAnchor from "@/components/LocaleAnchor";
