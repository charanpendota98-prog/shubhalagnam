"use client";
import Link from "@/components/LocaleLink";

import { useEffect, useRef, useState } from "react";
import { SITE_CONFIG } from "@/lib/site-config";
import { useSession, logout } from "@/lib/auth";
import { apiGet } from "@/lib/api";
import { Duo, useDuo } from "@/lib/duo";
import {baseLocalePath} from "@/lib/locale-path";
import { LangToggle, useLang } from "@/lib/lang";
import { useSupportBot } from "@/components/SupportBotProvider";
import {
  Home, HeartHandshake, RefreshCw, Star, Megaphone, Users, Wallet, Gift,
  Sparkles, ChevronDown, ScrollText, Scale, Coffee, IdCard, MapPin,
  CalendarDays, BookOpen, Store, ShieldCheck, BadgeCheck, UserCircle2,
  UserPlus, Landmark, ClipboardList, LogOut, Smartphone, HelpCircle,
  type LucideIcon,
} from "lucide-react";

type NavItem = { href: string; en: string; te: string; xl?: boolean };

/* ADVANCED-PASS 1 — Design system upgrade: emoji icons (🏠💘📢 etc.) swapped
   for a crisp, consistent SVG icon set. Emoji render wildly differently
   across OS/browser/font (chunky color glyphs on Android, thin outline on
   iOS, missing glyphs on some Linux fonts) which reads as "amateur" on a
   premium matrimony brand — a single vector icon set looks identical and
   polished everywhere. Keyed by href so the *same* destination always gets
   the *same* icon across desktop pills, the Studios dropdown and the
   mobile menu. The emoji field that used to sit on every NAV_* entry is gone
   rather than kept as dead data: a field nobody renders is a field somebody
   eventually renders by accident. */
const ICON_MAP: Record<string, LucideIcon> = {
  "/": Home,
  "/matches": HeartHandshake,
  "/second-marriage": RefreshCw,
  "/spotlight": Star,
  "/channels": Megaphone,
  "/castes": Users,
  "/pricing": Wallet,
  "/referral": Gift,
  "/referral/register": UserPlus,
  "/bureau": Landmark,
  "/vendors/register": ClipboardList,
  "/districts": MapPin,
  "/compare": Scale,
  "/pelli-choopulu": Coffee,
  "/me": UserCircle2,
  "/lagna-patrika": ScrollText,
  "/biodata": IdCard,
  "/muhurtham": CalendarDays,
  "/stories": BookOpen,
  "/vendors": Store,
  "/safety": ShieldCheck,
  "/verify": BadgeCheck,
  "/help": HelpCircle,
};
const NavIcon = ({ href, className = "w-4 h-4" }: { href: string; className?: string }) => {
  const Icon = ICON_MAP[href] || Sparkles;
  return <Icon className={className} strokeWidth={2.25} aria-hidden="true" />;
};

/* Desktop pills — neat & clean single labels */
const NAV_MAIN: NavItem[] = [
  { href: "/", en: "Home", te: "హోమ్" },
  { href: "/matches", en: "Matches", te: "సంబంధాలు" },
  { href: "/second-marriage", en: "Second Marriage", te: "పునర్వివాహం" },
  { href: "/spotlight", en: "Spotlight", te: "స్పాట్‌లైట్" },
  { href: "/channels", en: "Channels", te: "ఛానళ్లు" },
  // Keep common laptop widths uncluttered; these remain one tap away in the menu.
  { href: "/castes", en: "Communities", te: "కులాలు", xl: true },
  { href: "/pricing", en: "Payments", te: "చెల్లింపులు", xl: true },
  { href: "/referral", en: "Referral", te: "రెఫరల్", xl: true },
];

const NAV_EARN: NavItem[] = [
  { href: "/spotlight", en: "Promote Profile (Spotlight)", te: "ప్రొఫైల్ ప్రమోట్ (స్పాట్‌లైట్)" },
  { href: "/referral", en: "Referral dashboard", te: "రెఫరల్ డాష్‌బోర్డ్" },
  { href: "/referral/register", en: "Become a referrer", te: "రెఫరర్‌గా చేరండి" },
  { href: "/bureau", en: "Bureau (B2B)", te: "బ్యూరో (B2B)" },
  { href: "/vendors/register", en: "List your business", te: "మీ వ్యాపారం చేర్చండి" },
];

const NAV_MORE: NavItem[] = [
  { href: "/second-marriage", en: "Second Marriage (Remarriage)", te: "పునర్వివాహం" },
  { href: "/districts", en: "TS & AP Districts", te: "తెలంగాణ & ఆంధ్ర జిల్లాలు" },
  { href: "/compare", en: "Compare Profiles", te: "ప్రొఫైల్స్ పోల్చండి" },
  { href: "/pelli-choopulu", en: "Pelli Choopulu Guide", te: "పెళ్లి చూపుల గైడ్" },
  { href: "/me", en: "Account", te: "ఖాతా" },
  { href: "/lagna-patrika", en: "Lagna Patrika Studio", te: "శుభ లగ్న పత్రిక స్టూడియో" },
  { href: "/biodata", en: "Biodata Maker", te: "బయోడేటా మేకర్" },
  { href: "/muhurtham", en: "Muhurthams", te: "ముహూర్తాలు 2026-27" },
  { href: "/stories", en: "Stories", te: "కథలు" },
  { href: "/vendors", en: "Vendors", te: "వెండర్లు" },
  { href: "/safety", en: "Safety", te: "భద్రత" },
  { href: "/verify", en: "Verify profile", te: "ప్రొఫైల్ వెరిఫై" },
];

// Core destinations must remain available even when the bottom bar is absent
// (registration) or hidden between 1024px and the 1366px desktop breakpoint.
const NAV_MOBILE_MAIN: NavItem[] = [
  ...NAV_MAIN.filter((item) => ["/", "/matches", "/pricing", "/referral"].includes(item.href)),
  ...NAV_MORE.filter((item) => item.href === "/me"),
];
const NAV_MOBILE_EXPLORE: NavItem[] = [
  ...NAV_MAIN.filter((item) => ["/second-marriage", "/spotlight", "/channels", "/castes"].includes(item.href)),
  ...NAV_MORE.filter((item) => item.href === "/safety"),
];
const NAV_MOBILE_PARTNERS = NAV_EARN.filter((item) =>
  ["/referral/register", "/bureau", "/vendors/register"].includes(item.href),
);
const NAV_MOBILE_MORE = NAV_MORE.filter((item) => !["/second-marriage", "/me", "/safety"].includes(item.href));

// Keep the wide desktop header focused on the primary journeys. The remaining
// destinations stay available in this compact, keyboard-operable disclosure.
const NAV_DESKTOP_MORE: NavItem[] = [
  ...NAV_MOBILE_MAIN,
  { href: "/castes", en: "Communities", te: "కులాలు" },
  ...NAV_MORE.filter((item) => item.href !== "/me"),
];

/* 🔒 Admin (/admin, /growth, /admin/photos) is DELIBERATELY not linked anywhere in public UI
   (anti-scam) — team opens it by direct URL + X-Admin-Key only. */

export default function SiteHeader() {
  const duo = useDuo();
  const pathname = baseLocalePath(useBasePathname() || "/");
  const router = useLocaleRouter();
  const { lang } = useLang();
  const te = lang === "te";
  const support = useSupportBot();
  // A local ref on the button, handed to the provider in an effect: the launcher's element is
  // never read during render (react-hooks/refs), only registered so the panel can return focus
  // to it when it closes.
  const helpButtonRef = useRef<HTMLAnchorElement | null>(null);
  const registerLauncher = support?.setLauncher;
  useEffect(() => {
    registerLauncher?.(helpButtonRef.current);
    return () => registerLauncher?.(null);
  }, [registerLauncher]);
  const [studiosOpen, setStudiosOpen] = useState(false);
  const [moreOpen, setMoreOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const headerRef = useRef<HTMLElement>(null);
  const mobileMenuRef = useRef<HTMLDetailsElement>(null);
  const mobileMenuButtonRef = useRef<HTMLElement>(null);
  const previousPath = useRef(pathname);
  const mobileMenuPanelRef = useRef<HTMLDivElement>(null);
  const mobileMenuNavRef = useRef<HTMLElement>(null);
  const studiosRef = useRef<HTMLDivElement>(null);
  const studiosButtonRef = useRef<HTMLButtonElement>(null);
  const moreRef = useRef<HTMLDivElement>(null);
  const moreButtonRef = useRef<HTMLButtonElement>(null);
  // 🔐 WAVE 13 — show the persistent session chip only after server verification.
  const { tsapId, token, ready } = useSession();
  const [sessionVerification, setSessionVerification] = useState<{ token: string; valid: boolean } | null>(null);
  const [loggedOutToken, setLoggedOutToken] = useState("");
  useEffect(() => {
    if (!ready || (!token && !tsapId)) return;
    const sessionHint = token || tsapId;
    let active = true;
    apiGet<{ valid?: boolean }>("/api/auth/verify").then(({ ok, data }) => {
      if (!active) return;
      setSessionVerification({
        token: sessionHint,
        valid: !!(ok && (data as { valid?: boolean } | null)?.valid),
      });
    });
    return () => { active = false; };
  }, [ready, token, tsapId]);
  const sessionHint = token || tsapId;
  const sessionOk = ready && !!tsapId && sessionHint !== loggedOutToken &&
    sessionVerification?.token === sessionHint && sessionVerification.valid;

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 12);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  /* The sticky header is not one height: it is 94px on a 320px phone (the row
     wraps to two lines), 65px on a tablet and 57px on a desktop. Everything that
     has to clear it reads --header-h — scroll-padding-top for anchor landings,
     the mobile drawer's max-height, the sticky story rail — so publish the
     measured height instead of leaving them on a guessed 64/56px constant. */
  useEffect(() => {
    const el = headerRef.current;
    if (!el) return;
    const root = document.documentElement;
    const apply = () => {
      const h = Math.round(el.getBoundingClientRect().height);
      if (h > 0) root.style.setProperty("--header-h", `${h}px`);
    };
    apply();
    /* Before this measurement lands, scroll-padding-top is still the CSS
       fallback, so a page opened straight into a fragment (#main-content from
       the skip link, or any in-page anchor) lands with its target hidden under
       the header — 18px under it on a 320px phone, where the header is 94px and
       the fallback says 64px. The browser does not re-scroll when the padding
       changes, so correct the landing here once the real height is known. */
    const correctFragmentLanding = () => {
      const id = location.hash.replace(/^#/, "");
      if (!id) return;
      const target = document.getElementById(decodeURIComponent(id));
      if (!target) return;
      const headerBottom = el.getBoundingClientRect().bottom;
      const gap = target.getBoundingClientRect().top - headerBottom;
      if (gap < -1) window.scrollBy(0, gap - 12);
    };
    correctFragmentLanding();
    /* The page has to work where ResizeObserver does not exist: a spec sets it
       to undefined on purpose because older browsers do not have it either, and
       an unconditional construct threw inside this effect, took the render with
       it and left the page without its buttons. Construct it only when it is
       there; the resize listener below covers the same ground when it is not. */
    const observer = typeof ResizeObserver === "function" ? new ResizeObserver(apply) : null;
    observer?.observe(el);
    window.addEventListener("resize", apply);
    window.addEventListener("hashchange", correctFragmentLanding);
    return () => {
      observer?.disconnect();
      window.removeEventListener("resize", apply);
      window.removeEventListener("hashchange", correctFragmentLanding);
      root.style.removeProperty("--header-h");
    };
  }, []);

  useEffect(() => {
    const changed = previousPath.current !== pathname;
    previousPath.current = pathname;
    const frameId = window.requestAnimationFrame(() => {
      // An early native tap may already have opened it. Do not close on first hydration.
      if (changed && mobileMenuRef.current) mobileMenuRef.current.open = false;
      setStudiosOpen(false);
      setMoreOpen(false);
    });
    return () => window.cancelAnimationFrame(frameId);
  }, [pathname]);

  // Native open/close has no React event or state. After hydration, keep the
  // existing focus and Escape behavior as progressive enhancements.
  useEffect(() => {
    const menu = mobileMenuRef.current;
    if (!menu) return;
    /* A closed drawer is not there, and it has to say so in every engine.
       `visibility` alone lands only after its transition delay - it is delayed
       on purpose, so the collapse can be watched - and for that quarter second
       a browser that still paints the closed <details> content keeps every
       control inside it live: a tap at a menu item's old coordinate lands on
       the item. inert states the same thing for pointer input, focus and the
       accessibility tree at once, and CSS carries pointer-events: none for the
       engines and the pre-hydration taps where this attribute is not set yet.
       Synced here rather than through React state because the open attribute is
       the native source of truth and this element is a native disclosure. */
    const nav = mobileMenuNavRef.current;
    const sync = () => { nav?.toggleAttribute("inert", !menu.open); };
    sync();
    let frameId = 0;
    const onToggle = () => {
      sync();
      window.cancelAnimationFrame(frameId);
      if (menu.open) frameId = window.requestAnimationFrame(() => {
        if (menu.open && document.activeElement === mobileMenuButtonRef.current) {
          mobileMenuPanelRef.current?.querySelector<HTMLElement>('a[href], button:not([disabled]), summary')?.focus();
        }
      });
    };
    menu.addEventListener("toggle", onToggle);
    return () => {
      menu.removeEventListener("toggle", onToggle);
      window.cancelAnimationFrame(frameId);
    };
  }, []);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      const active = document.activeElement;
      const menu = mobileMenuRef.current;
      if (studiosOpen && studiosRef.current?.contains(active)) studiosButtonRef.current?.focus();
      else if (moreOpen && moreRef.current?.contains(active)) moreButtonRef.current?.focus();
      else if (menu?.open) mobileMenuButtonRef.current?.focus();
      if (menu?.open) menu.open = false;
      setStudiosOpen(false);
      setMoreOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [studiosOpen, moreOpen]);

  const isActive = (href: string) =>
    href === "/" ? pathname === "/" : pathname.startsWith(href);

  const groupTitle = (en: string, teL: string) => (
    // Gold for a label this size has to clear 4.5:1 on the cream panel: gold-deep (#B8912A) measures
    // 2.78:1 there, which is why axe flagged all three group labels. --ds-gold-text (#8A6A1F) is the
    // palette's own text-safe gold and measures 4.76:1. The size and weight are unchanged.
    <div data-drawer-group="" className="px-4 pt-3 pb-1 text-[10px] font-extrabold uppercase tracking-[0.14em] text-[color:var(--ds-gold-text)]">
      {te ? teL : en}
    </div>
  );

  const menuLink = (n: NavItem) => (
    <Link
      key={n.href}
      href={n.href}
      aria-current={isActive(n.href) ? "page" : undefined}
      className={`flex min-h-11 items-center gap-2.5 px-4 py-2.5 rounded-xl text-sm font-semibold transition ${
        isActive(n.href) ? "bg-maroon text-white shadow-soft" : "text-ink/80 hover:bg-white"
      }`}
    >
      <span className="w-6 flex items-center justify-center text-maroon/70">
        <NavIcon href={n.href} className="w-[18px] h-[18px]" />
      </span>
      <Duo en={n.en} te={n.te} />
      {isActive(n.href) && <span aria-hidden="true" className="ml-auto text-[10px] opacity-80">●</span>}
    </Link>
  );

  return (
    <header
      ref={headerRef}
      className={`brand-header sticky top-0 z-50 no-print border-b transition-shadow duration-300 ${
        scrolled ? "is-scrolled border-gold/35 shadow-[0_8px_26px_rgba(74,12,34,.1)]" : "border-gold/20"
      }`}
    >
      <div className="header-row max-w-[1440px] mx-auto px-3 sm:px-4 h-16 lg:h-14 flex items-center justify-between gap-2">
        {/* One clean wordmark: the selected language controls every visible label. */}
        <Link href="/" className="flex items-center gap-2.5 min-w-0 flex-1 focus-brand rounded-xl header-home">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={SITE_CONFIG.logoImage} alt="" width={44} height={44}
            className="w-10 h-10 lg:w-8 lg:h-8 rounded-xl lg:rounded-lg object-cover shadow-[0_5px_14px_rgba(122,12,46,.18)] ring-1 ring-maroon/10 shrink-0" />
          <span className="sr-only">{te ? "హోమ్: " : "Home: "}</span>
          <div className="brand-lockup min-w-0">
            <div className="brand-name">
              <span className="brand-name-primary">Mana</span>{" "}
              <span className="brand-name-accent">Vivaha</span>
              <span className="brand-spark" aria-hidden="true">✦</span>
            </div>
            <div className="brand-name-telugu telugu">
              <span className="brand-name-primary">మన</span>{" "}
              <span className="brand-name-accent">వివాహ</span>
            </div>
          </div>
        </Link>

        {/* Desktop nav */}
        <nav className="hidden min-[1366px]:flex items-center gap-1" aria-label={te ? "ప్రధాన నావిగేషన్" : "Main navigation"}>
          {NAV_MAIN.filter((n) => ["/matches", "/second-marriage", "/spotlight", "/channels"].includes(n.href)).map((n) => (
            <Link
              key={n.href}
              href={n.href}
              title={duo(n.en, n.te)}
              aria-current={isActive(n.href) ? "page" : undefined}
              className={`inline-flex items-center gap-1.5 px-2.5 py-2 rounded-full whitespace-nowrap text-[12px] font-semibold transition ${
                isActive(n.href)
                  ? "bg-maroon text-white shadow-soft"
                  : "text-ink/75 hover:text-maroon hover:bg-maroon-soft"
              }`}
            >
              <NavIcon href={n.href} className={`w-[15px] h-[15px] ${isActive(n.href) ? "text-white" : "text-maroon/60"}`} />
              {te ? n.te : n.en}
            </Link>
          ))}

          {/* Studios Dropdown for Desktop */}
          <div
            ref={studiosRef}
            className="relative"
            onBlur={(event) => {
              if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setStudiosOpen(false);
            }}
          >
            <button
              ref={studiosButtonRef}
              type="button"
              onClick={() => { setStudiosOpen((value) => !value); setMoreOpen(false); }}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-full text-[13px] font-semibold text-ink/75 hover:text-maroon hover:bg-maroon-soft transition"
              aria-expanded={studiosOpen}
              aria-controls="desktop-studios-menu"
            >
              <Sparkles className="w-[15px] h-[15px] text-gold-deep" strokeWidth={2.25} aria-hidden="true" />
              <span>{te ? "సేవలు" : "Studios"}</span>
              <ChevronDown className={`w-3.5 h-3.5 text-gray-400 transition-transform duration-200 ${studiosOpen ? "rotate-180" : ""}`} strokeWidth={2.5} aria-hidden="true" />
            </button>

            <div
              id="desktop-studios-menu"
              aria-hidden={!studiosOpen}
              inert={!studiosOpen}
              className={`absolute left-0 top-full mt-1.5 w-64 max-h-[min(75vh,36rem)] overflow-y-auto bg-white/95 backdrop-blur-md rounded-2xl shadow-xl border border-gold/30 p-2 transition-all duration-200 z-50 ${studiosOpen ? "visible opacity-100 translate-y-0" : "invisible pointer-events-none opacity-0 translate-y-2"}`}
            >
              <Link
                href="/lagna-patrika"
                className="flex items-center gap-3 p-2.5 rounded-xl hover:bg-gold/10 text-xs font-bold text-gray-800 hover:text-maroon transition"
              >
                <ScrollText className="w-[18px] h-[18px] text-maroon/70 shrink-0" strokeWidth={2} aria-hidden="true" />
                <div>
                  <div>{te ? "శుభ లగ్న పత్రిక స్టూడియో" : "Lagna Patrika Studio"}</div>
                  <div className="text-[10px] font-normal text-gray-500">{te ? "4 రాయల్ థీమ్స్ • HD JPG" : "Royal Wedding Invitations"}</div>
                </div>
              </Link>
              <Link
                href="/compare"
                className="flex items-center gap-3 p-2.5 rounded-xl hover:bg-gold/10 text-xs font-bold text-gray-800 hover:text-maroon transition"
              >
                <Scale className="w-[18px] h-[18px] text-maroon/70 shrink-0" strokeWidth={2} aria-hidden="true" />
                <div>
                  <div>{te ? "ప్రొఫైల్స్ పోల్చండి" : "Compare Profiles"}</div>
                  <div className="text-[10px] font-normal text-gray-500">{te ? "ప్రొఫైల్ వివరాలు పక్కపక్కన పోల్చండి" : "Compare profile details side by side"}</div>
                </div>
              </Link>
              <Link
                href="/pelli-choopulu"
                className="flex items-center gap-3 p-2.5 rounded-xl hover:bg-gold/10 text-xs font-bold text-gray-800 hover:text-maroon transition"
              >
                <Coffee className="w-[18px] h-[18px] text-maroon/70 shrink-0" strokeWidth={2} aria-hidden="true" />
                <div>
                  <div>{te ? "పెళ్లి చూపుల గైడ్" : "Pelli Choopulu Guide"}</div>
                  <div className="text-[10px] font-normal text-gray-500">{te ? "ఆచారాలు & పెద్దల చెక్‌లిస్ట్" : "Etiquette & 1-on-1 Questions"}</div>
                </div>
              </Link>
              <Link
                href="/biodata"
                className="flex items-center gap-3 p-2.5 rounded-xl hover:bg-gold/10 text-xs font-bold text-gray-800 hover:text-maroon transition"
              >
                <IdCard className="w-[18px] h-[18px] text-maroon/70 shrink-0" strokeWidth={2} aria-hidden="true" />
                <div>
                  <div>{te ? "తెలుగు బయోడేటా మేకర్" : "Free Biodata Maker"}</div>
                  <div className="text-[10px] font-normal text-gray-500">{te ? "1 నిమిషంలో ఉచిత HD కార్డ్" : "Instant Wedding Biodata"}</div>
                </div>
              </Link>
              <Link
                href="/districts"
                className="flex items-center gap-3 p-2.5 rounded-xl hover:bg-gold/10 text-xs font-bold text-gray-800 hover:text-maroon transition"
              >
                <MapPin className="w-[18px] h-[18px] text-maroon/70 shrink-0" strokeWidth={2} aria-hidden="true" />
                <div>
                  <div>{te ? "తెలంగాణ & ఆంధ్ర జిల్లాలు" : "TS & AP Districts"}</div>
                  <div className="text-[10px] font-normal text-gray-500">{te ? "స్థానిక ప్రాంతాల సంబంధాలు" : "District-wise Matching"}</div>
                </div>
              </Link>
              <Link
                href="/muhurtham"
                className="flex items-center gap-3 p-2.5 rounded-xl hover:bg-gold/10 text-xs font-bold text-gray-800 hover:text-maroon transition"
              >
                <CalendarDays className="w-[18px] h-[18px] text-maroon/70 shrink-0" strokeWidth={2} aria-hidden="true" />
                <div>
                  <div>{te ? "వివాహ ముహూర్తాలు 2026-27" : "Muhurtham Calendar"}</div>
                  <div className="text-[10px] font-normal text-gray-500">{te ? "తిథి, నక్షత్రం, లగ్న వివరాలు" : "Auspicious Wedding Dates"}</div>
                </div>
              </Link>
            </div>
          </div>

          <div
            ref={moreRef}
            className="relative"
            onBlur={(event) => {
              if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setMoreOpen(false);
            }}
          >
            <button
              ref={moreButtonRef}
              type="button"
              onClick={() => { setMoreOpen((value) => !value); setStudiosOpen(false); }}
              className={`inline-flex items-center gap-1 px-3 py-2 rounded-full text-[12px] font-semibold transition ${moreOpen ? "bg-maroon-soft text-maroon" : "text-ink/75 hover:text-maroon hover:bg-maroon-soft"}`}
              aria-expanded={moreOpen}
              aria-controls="desktop-more-menu"
            >
              <span>{te ? "మరిన్ని" : "More"}</span>
              <ChevronDown className={`w-3.5 h-3.5 text-gray-400 transition-transform duration-200 ${moreOpen ? "rotate-180" : ""}`} strokeWidth={2.5} aria-hidden="true" />
            </button>
            <div
              id="desktop-more-menu"
              aria-hidden={!moreOpen}
              inert={!moreOpen}
              className={`absolute right-0 top-full mt-1.5 w-64 max-h-[min(75vh,36rem)] overflow-y-auto bg-white/95 backdrop-blur-md rounded-2xl shadow-xl border border-gold/30 p-2 transition-all duration-200 z-50 ${moreOpen ? "visible opacity-100 translate-y-0" : "invisible pointer-events-none opacity-0 translate-y-2"}`}
            >
              {/* The menu disclosure is hidden from 1366 up, so the same entry lives
                  here for the widths where that menu does not exist. */}
              <Link
                href="/help"
                aria-current={isActive("/help") ? "page" : undefined}
                className={`flex items-center gap-3 px-3 py-2 rounded-xl text-xs font-semibold transition ${isActive("/help") ? "bg-maroon text-white" : "text-ink/80 hover:bg-gold/10 hover:text-maroon"}`}
              >
                <span className="w-5 flex items-center justify-center shrink-0">
                  <NavIcon href="/help" className="w-4 h-4" />
                </span>
                <Duo en="Help" te="సహాయం" />
              </Link>
              {NAV_DESKTOP_MORE.map((item) => (
                <Link
                  key={item.href}
                  href={item.href}
                  aria-current={isActive(item.href) ? "page" : undefined}
                  className={`flex items-center gap-3 px-3 py-2 rounded-xl text-xs font-semibold transition ${isActive(item.href) ? "bg-maroon text-white" : "text-ink/80 hover:bg-gold/10 hover:text-maroon"}`}
                >
                  <span className="w-5 flex items-center justify-center shrink-0">
                    <NavIcon href={item.href} className="w-4 h-4" />
                  </span>
                  <Duo en={item.en} te={item.te} />
                </Link>
              ))}
            </div>
          </div>
        </nav>

        {/* Right actions */}
        <div className="header-actions flex items-center gap-1.5 sm:gap-2 shrink-0">
          {/* Help sits in the control row beside the language toggle: it is the one row a
              thumb reaches without scrolling on every route. It used to sit in the page
              flow at the end of the shell, where on a 390x844 phone its box measured
              y = 1,373 in one run and y = 2,426 in another, so finding support meant
              scrolling to the bottom of the page. The button renders from the first client
              render and only a definite "off" from /api/support-bot/config hides it. */}
          {support?.available && (
            /* An anchor, not a button, so the control exists before React does. A tap that
               lands before hydration follows href to /help, which is a real 200 page; once
               hydration is in, the click opens the panel instead. A button here meant the
               pre-hydration tap ran no handler at all and did nothing, which is the worst
               answer for the one control a visitor reaches for when something has gone wrong.
               Measured on 7ae5462a at 390: the first tap was swallowed and a second one was
               needed. No disabled state and no second-tap instruction: the fallback is a page. */
            <a
              href="/help"
              ref={helpButtonRef}
              onClick={(event) => {
                event.preventDefault();
                support.setOpen(true);
              }}
              aria-label={te ? "హెల్ప్ chat తెరవండి" : "Open help chat"}
              className="header-auth-pill focus-brand inline-flex min-h-11 min-w-11 items-center justify-center gap-1.5 rounded-full border border-maroon/25 px-2 text-[13px] font-bold text-maroon hover:bg-maroon-soft transition"
            >
              <HelpCircle className="w-[15px] h-[15px]" strokeWidth={2.25} aria-hidden="true" />
              <span className="hidden min-[1366px]:inline">{te ? "సహాయం" : "Help"}</span>
            </a>
          )}
          {/* One language control at every width: the labelled toggle. Its two
              buttons each carry the accessible name of the language they select
              and aria-pressed for the current one, which is the contract
              a11y.spec.ts:39 (label-content-name-mismatch) and the specs that
              find the current-language button by name both measure. The 44x44
              globe that stood here from d2d2823d named itself for the other
              language, carried no aria-pressed and kept its visible badge inside
              an aria-hidden span, so it failed all of them at once. */}
          <LangToggle compact />
          {/* The auth pills and the menu travel together: below 520px this group
              moves to its own row under the brand, so the language toggle can
              stay visible beside the brand instead of being hidden. */}
          <div className="header-pills flex items-center gap-1.5 sm:gap-2 min-w-0">
          {ready && tsapId && sessionOk ? (
            /* The chip shows the TSAP id today. If it ever shows a name, read the note in
               src/lib/auth.ts first: safe_user's "—" is a key-missing fallback, so an empty
               string is a real possibility and `|| "—"` is the check that covers both. */
            <span data-session-chip className="hidden sm:inline-flex items-center gap-1.5 px-3.5 py-2 text-[13px] font-semibold border border-emerald-300 bg-emerald-50 text-emerald-800 rounded-full">
              <Link href="/me" className="tap-pad relative inline-flex items-center gap-1.5 hover:underline">
                <UserCircle2 className="w-[15px] h-[15px]" strokeWidth={2.25} aria-hidden="true" />
                {tsapId.length > 14 ? `${tsapId.slice(0, 9)}…${tsapId.slice(-4)}` : tsapId}
              </Link>
              <button type="button"
                onClick={() => { logout(); setLoggedOutToken(token); router.replace("/"); }}
                className="tap-pad relative ml-1 inline-flex items-center justify-center rounded-full bg-emerald-200 p-1 hover:bg-emerald-300"
                aria-label="Logout"
              >
                <LogOut className="w-3 h-3" strokeWidth={2.5} aria-hidden="true" />
              </button>
            </span>
          ) : (
            <Link
              href="/login"
              className="header-auth-pill header-login-pill hidden lg:inline-flex items-center gap-1.5 px-3.5 py-2 text-[13px] font-bold border border-maroon/30 text-maroon rounded-full hover:bg-maroon-soft transition"
            >
              <Smartphone className="hidden sm:block w-[15px] h-[15px]" strokeWidth={2.25} aria-hidden="true" />
              <span>{te ? "లాగిన్" : "Login"}</span>
            </Link>
          )}
          {/* A member who is already signed in is not a prospective registrant:
              the register pill used to sit beside their own account chip. */}
          {!(ready && tsapId && sessionOk) && (
            <Link
              href="/register"
              className="header-auth-pill header-auth-pill--register inline-flex px-4 py-2 rounded-full text-[13px] font-black maroon-gradient text-white shadow-soft hover:shadow-brand transition whitespace-nowrap"
            >
              <span className="hidden min-[1366px]:inline">{te ? "ఉచితంగా రిజిస్టర్ చేసుకోండి" : "Register free"}</span>
              <span className="min-[1366px]:hidden">{te ? "రిజిస్టర్" : "Register"}</span>
            </Link>
          )}
          <details className="header-menu-disclosure min-[1366px]:hidden" ref={mobileMenuRef} suppressHydrationWarning>
            <summary
              aria-label="Menu"
              aria-controls="mobile-menu"
              ref={mobileMenuButtonRef}
              className="header-menu-button min-h-11 min-w-11 rounded-xl border border-maroon/20 flex items-center justify-center text-maroon focus-brand"
            >
              <span className="header-menu-glyph relative block w-5 h-3.5" aria-hidden="true">
                <span className="absolute top-0 left-0 h-0.5 w-5 bg-maroon rounded transition-all" />
                <span className="absolute top-1.5 left-0 h-0.5 w-5 bg-maroon rounded transition-all" />
                <span className="absolute top-3 left-0 h-0.5 w-5 bg-maroon rounded transition-all" />
              </span>
            </summary>
            <nav
              id="mobile-menu"
              ref={mobileMenuNavRef}
              aria-label={te ? "ఫోన్ నావిగేషన్" : "Mobile navigation"}
              className="mobile-menu min-[1366px]:hidden"
            >
              <div ref={mobileMenuPanelRef} className="mobile-menu__panel bg-[#fffdf8] shadow-xl border-t border-gold/25 px-4 pt-1 pb-4 overscroll-contain menu-scroll">
                {/* Help is the first thing in the menu, on every route. It used to be
                    a floating pill in the bottom-right corner, which covered the
                    contents index on /privacy at 390 (the link's own centre returned
                    the pill from elementFromPoint) and the max-height select on the
                    home search card at 1280. The launcher itself now sits in its slot
                    above the footer; this entry is what keeps help reachable from
                    anywhere without a floating layer. */}
                <Link
                  href="/help"
                  aria-current={isActive("/help") ? "page" : undefined}
                  className="mb-2 flex min-h-11 items-center gap-2.5 rounded-xl border border-maroon/25 bg-white px-3 py-2.5 text-sm font-bold text-maroon"
                >
                  <span className="w-6 flex items-center justify-center text-maroon/70">
                    <NavIcon href="/help" className="w-[18px] h-[18px]" />
                  </span>
                  <Duo en="Help" te="సహాయం" />
                </Link>
                <div className={`mb-2 grid ${sessionOk ? "grid-cols-2 gap-2" : "grid-cols-1"} border-b border-gold/25 pb-3`}>
                  <Link
                    href={sessionOk ? "/me" : "/login"}
                    className="inline-flex min-h-11 items-center justify-center gap-1.5 rounded-xl border border-maroon/25 bg-white px-3 py-2.5 text-sm font-bold text-maroon"
                  >
                    {sessionOk ? <UserCircle2 className="h-4 w-4" aria-hidden="true" /> : <Smartphone className="h-4 w-4" aria-hidden="true" />}
                    {sessionOk ? (te ? "నా ఖాతా" : "My account") : (te ? "లాగిన్" : "Login")}
                  </Link>
                  {sessionOk && (
                    // The desktop session chip that carries the logout button is
                    // hidden below 640px, so on a phone (a shared family phone in
                    // particular) this menu is the only place to sign out.
                    <button
                      type="button"
                      onClick={() => { void logout(); setLoggedOutToken(token); if (mobileMenuRef.current) mobileMenuRef.current.open = false; router.replace("/"); }}
                      className="inline-flex min-h-11 items-center justify-center gap-1.5 rounded-xl border border-maroon/25 bg-white px-3 py-2.5 text-sm font-bold text-maroon"
                    >
                      <LogOut className="h-4 w-4" aria-hidden="true" />
                      {te ? "లాగ్ అవుట్" : "Sign out"}
                    </button>
                  )}
                </div>
                {groupTitle("Menu", "మెనూ")}
                <div className="space-y-1">
                  {NAV_MOBILE_MAIN.map(menuLink)}
                </div>
                {groupTitle("Explore", "అన్వేషించండి")}
                <div className="space-y-1">
                  {NAV_MOBILE_EXPLORE.map(menuLink)}
                </div>
                {groupTitle("Partners", "భాగస్వాములు")}
                <div className="space-y-1">
                  {NAV_MOBILE_PARTNERS.map(menuLink)}
                </div>
                <details className="group mt-2 rounded-2xl border border-gold/25 bg-white/60">
                  <summary className="flex min-h-12 cursor-pointer list-none items-center justify-between gap-3 rounded-2xl px-4 py-3 text-sm font-bold text-ink/80 focus-brand [&::-webkit-details-marker]:hidden">
                    <Duo en="Tools & resources" te="సాధనాలు & సమాచారం" />
                    <ChevronDown className="h-4 w-4 shrink-0 text-gray-500 transition-transform group-open:rotate-180" aria-hidden="true" />
                  </summary>
                  <div className="space-y-1 px-1 pb-1">
                    {NAV_MOBILE_MORE.map(menuLink)}
                  </div>
                </details>
                <div className="flex justify-center pt-3">
                  <LangToggle />
                </div>
              </div>
            </nav>
          </details>
          </div>
        </div>
      </div>
    </header>
  );
}

import {useLocaleRouter,useBasePathname} from "@/lib/locale-navigation";
