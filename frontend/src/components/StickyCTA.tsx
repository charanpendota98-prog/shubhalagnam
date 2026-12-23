"use client";
import Link from "@/components/LocaleLink";

import { useEffect, useRef } from "react";
import { useLang } from "@/lib/lang";
import { useBasePathname } from "@/lib/locale-navigation";
import { BOTTOM_NAV, type BottomNavIcon } from "@/lib/bottom-nav";
import { Home, HeartHandshake, Wallet, UserCircle2, Mail, type LucideIcon } from "lucide-react";

/** Mobile app navigation — Modern, Thumb-friendly, Top Matrimony App Standard. */
/* R14 FIX: Pricing add చేశాం — desktop nav లో direct గా కనిపించేది, కానీ మొబైల్
 * bottom nav లో లేకపోవడం వల్ల మొబైల్ users కి hamburger menu తెరిచే వరకు
 * ధరలు చూసే direct access ఉండేది కాదు (audit flagged this). */
/* ADVANCED-PASS 1 — Emoji icons ని SiteHeader లో వాడిన అదే Lucide SVG icon
 * set తో replace చేశాం (Home/HeartHandshake/Wallet/Star/Gift/UserCircle2) —
 * ఇప్పుడు desktop header, Studios dropdown, మరియు ఈ mobile bottom nav అన్నీ
 * ఒకే consistent icon language వాడతాయి (design-system thinking), మరియు
 * active tab కి ఒక soft "pill" highlight + లేచినట్టు కనిపించే scale +
 * underline dot — ఇది Instagram/top-tier app స్థాయి bottom-nav feel ఇస్తుంది. */
const ICONS: Record<BottomNavIcon, LucideIcon> = {
  home: Home,
  matches: HeartHandshake,
  requests: Mail,
  payments: Wallet,
  account: UserCircle2,
};

export default function StickyCTA() {
  const navRef = useRef<HTMLElement>(null);
  const pathname = useBasePathname();
  const { lang } = useLang();

  /* The tab bar's real height is 65px plus the iOS home-indicator inset, and the
     inset is only non-zero when the browser reports one. Publish the measured
     height so the page can reserve exactly that much space: a guessed 64px left
     the last pixel of every page under the bar's top border, and any future
     change to the bar's own padding would silently reopen the gap. */
  useEffect(() => {
    const el = navRef.current;
    const root = document.documentElement;
    if (!el) return;
    const apply = () => {
      const h = el.getBoundingClientRect().height;
      if (h > 0) root.style.setProperty("--bottom-nav-h", `${h}px`);
      else root.style.removeProperty("--bottom-nav-h");
    };
    apply();
    /* Same rule as the header: no ResizeObserver, no observer. The resize
       listener below still updates the measurement. */
    const observer = typeof ResizeObserver === "function" ? new ResizeObserver(apply) : null;
    observer?.observe(el);
    window.addEventListener("resize", apply);
    return () => {
      observer?.disconnect();
      window.removeEventListener("resize", apply);
      root.style.removeProperty("--bottom-nav-h");
    };
  }, [pathname]);

  // Login is a focused sign-in task; hiding the app tabs prevents overlap with its submit action.
  if (pathname?.startsWith("/register") || pathname?.startsWith("/login")) return null;

  return (
    <nav ref={navRef} className="mobile-bottom-nav no-print lg:hidden border-t border-gold/30 bg-white/95 backdrop-blur-md shadow-lg" aria-label={lang === "te" ? "ఫోన్ నావిగేషన్" : "Mobile navigation"}>
      <div className="mx-auto flex h-[64px] max-w-lg items-center justify-around px-1.5">
        {BOTTOM_NAV.map((item) => {
          const active = item.href === "/"
            ? pathname === "/"
            : pathname?.startsWith(item.href);
          const Icon = ICONS[item.icon];
          return (
            <Link
              key={item.href}
              href={item.href}
              className="group flex flex-col items-center justify-center flex-1 h-full gap-0.5"
              aria-current={active ? "page" : undefined}
            >
              <span
                className={`flex items-center justify-center w-9 h-7 max-w-full rounded-full transition-all duration-200 ${
                  active ? "bg-maroon-soft scale-110" : "group-active:bg-gray-100"
                }`}
              >
                <Icon
                  className={`w-[19px] h-[19px] transition-colors ${active ? "text-maroon" : "text-gray-400 group-hover:text-maroon/70"}`}
                  strokeWidth={active ? 2.5 : 2}
                  fill={active ? "currentColor" : "none"}
                  fillOpacity={active ? 0.12 : 0}
                  aria-hidden="true"
                />
              </span>
              <span className={`text-[10px] tracking-tight truncate transition-colors ${active ? "font-extrabold text-maroon" : "font-bold text-gray-600 group-hover:text-maroon/70"}`}>
                {lang === "te" ? item.te : item.en}
              </span>
            </Link>
          );
        })}
      </div>
    </nav>
  );
}
