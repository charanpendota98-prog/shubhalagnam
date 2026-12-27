"use client";

/**
 * PWA service-worker registration and optional install guidance.
 * Eligible browsers can show their native install prompt; iOS receives manual
 * Add to Home Screen steps. Other components may open the guidance via the
 * `tsap:install-show` event when an explicit install control is available.
 * Scope: iOS has no install event, so it only sees the bar through that manual
 * event (never auto-shown); the cooldown still applies to the auto prompt only.
 */
import { useEffect, useRef, useState } from "react";

import { useLang } from "@/lib/lang";

// 🔐 Auth screens lo install bar vaddhu — form fields ni cover chestundi.
const AUTH_ROUTE_PREFIXES = ["/login", "/register", "/verify"];
const isAuthRoute = (p: string) =>
  AUTH_ROUTE_PREFIXES.some((x) => p === x || p.startsWith(x + "/"));

// 🏠 Home only. An install prompt belongs where a visitor has just had a reason
// to come back; over a list a member is reading it is an uninvited fixed layer
// on top of their content. It covered text on every route until this gate, and
// the page underneath had no way to reserve the strip it paints over.
const isHomeRoute = (p: string) => p === "/" || p === "";

// "Later" is a cooldown, not a permanent no. The legacy boolean key
// (tsap_pwa_dismissed) hid the bar forever; it is migrated to a timestamp so
// the prompt can come back once, politely, after the cooldown.
const DISMISSED_AT_KEY = "tsap_pwa_dismissed_at";
const LEGACY_DISMISSED_KEY = "tsap_pwa_dismissed";
// Set once the app is installed (appinstalled or an accepted native prompt), so
// the bar never returns even where appinstalled does not fire on a later load.
const INSTALLED_KEY = "tsap_pwa_installed";
const COOLDOWN_DAYS = (() => {
  const n = Number(process.env.NEXT_PUBLIC_PWA_COOLDOWN_DAYS);
  return Number.isFinite(n) && n >= 1 && n <= 90 ? n : 14;
})();
export const PWA_COOLDOWN_MS = COOLDOWN_DAYS * 24 * 60 * 60 * 1000;

/** True while the member's last "Later" is still inside the cooldown. Blocked
 *  or broken storage counts as in-cooldown: never nag when we cannot remember. */
export function pwaInCooldown(now = Date.now()): boolean {
  try {
    if (localStorage.getItem(INSTALLED_KEY)) return true;
    if (localStorage.getItem(LEGACY_DISMISSED_KEY)) {
      // Migrate once: the old dismissal starts a fresh cooldown today.
      if (!localStorage.getItem(DISMISSED_AT_KEY)) localStorage.setItem(DISMISSED_AT_KEY, new Date(now).toISOString());
      localStorage.removeItem(LEGACY_DISMISSED_KEY);
    }
    const raw = localStorage.getItem(DISMISSED_AT_KEY);
    if (!raw) return false;
    const at = Date.parse(raw);
    if (!Number.isFinite(at)) return true;           // corrupt value: stay quiet, same policy as unreadable storage
    if (at > now) return true;                        // clock moved back: stay quiet rather than nag
    return now - at < PWA_COOLDOWN_MS;
  } catch {
    return true;
  }
}

function rememberInstalled(): void {
  try { localStorage.setItem(INSTALLED_KEY, "1"); } catch { /* storage blocked */ }
}

function rememberDismissal(): void {
  try { localStorage.setItem(DISMISSED_AT_KEY, new Date().toISOString()); } catch { /* storage blocked */ }
}

export default function PWA() {
  const { lang } = useLang();
  const te = lang === "te";
  const pathname = useBasePathname() || "";
  const pathRef = useRef(pathname);
  const [show, setShow] = useState(false);
  const [promptEvent, setPromptEvent] = useState<any>(null);
  const [isIOS, setIsIOS] = useState(false);
  const [installed, setInstalled] = useState(false);
  const barRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    pathRef.current = pathname;
  }, [pathname]);

  // Auth screen ki navigate ayite visible bar ni kuda hide cheyi — and anywhere
  // that is not home, because the bar is a home-page prompt now.
  useEffect(() => {
    if (!isHomeRoute(pathname || "") || isAuthRoute(pathname || "")) setShow(false);
  }, [pathname]);

  useEffect(() => {
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(() => undefined);
    }
    const ua = navigator.userAgent || "";
    setIsIOS(/iphone|ipad|ipod/i.test(ua));
    const standalone =
      window.matchMedia("(display-mode: standalone)").matches ||
      (navigator as any).standalone === true;
    if (standalone) setInstalled(true);
    const onPrompt = (e: Event) => {
      e.preventDefault();
      setPromptEvent(e);
      // Auto-show only after the visitor has scrolled past the hero, and never
      // on auth screens: the bar overlaps the phone/password fields on mobile
      // login, and on the home page it covered the hero before anyone had read
      // a word of it (manual install events from explicit controls still work
      // everywhere).
    };
    const armBar = () => {
      if (!isHomeRoute(pathRef.current)) return false;
      if (pwaInCooldown()) return false;
      if (isAuthRoute(pathRef.current)) return false;
      setShow(true);
      return true;
    };
    const onScroll = () => {
      // Past the hero, not merely nudged: a restored scroll position or a deep
      // anchor counts too, so this also fires without a fresh gesture.
      if (window.scrollY <= Math.max(560, window.innerHeight * 0.8)) return;
      if (armBar()) window.removeEventListener("scroll", onScroll);
    };
    // An explicit install control is still only honoured on home: the bar has
    // no reserved strip on any other route, so opening it there would cover
    // content with nothing underneath it holding space.
    const onManual = () => { if (isHomeRoute(pathRef.current)) setShow(true); };
    const onInstalled = () => { rememberInstalled(); setInstalled(true); setShow(false); };
    // Another tab dismissed the bar: hide it here too.
    const onStorage = (e: StorageEvent) => { if (e.key === DISMISSED_AT_KEY && e.newValue) setShow(false); };
    window.addEventListener("storage", onStorage);
    window.addEventListener("beforeinstallprompt", onPrompt);
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
    window.addEventListener("tsap:install-show", onManual);
    window.addEventListener("appinstalled", onInstalled);
    return () => {
      window.removeEventListener("beforeinstallprompt", onPrompt);
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("tsap:install-show", onManual);
      window.removeEventListener("appinstalled", onInstalled);
      window.removeEventListener("storage", onStorage);
    };
  }, []);

  const install = async () => {
    try {
      if (promptEvent) {
        await promptEvent.prompt();
        const choice = await promptEvent.userChoice;
        if (choice && choice.outcome === "dismissed") rememberDismissal();   // declined the native sheet: same cooldown
        else { rememberInstalled(); try { localStorage.removeItem(DISMISSED_AT_KEY); } catch { /* storage blocked */ } }
        setPromptEvent(null);   // a beforeinstallprompt event can be used once
      }
      setShow(false);
    } catch { setPromptEvent(null); setShow(false); }
  };

  const close = () => {
    setShow(false);
    rememberDismissal();
  };

  // 🛡️ R10 — StickyCTA tho bottom overlap vaddhu: ee bar visible ayite CTA bar hide
  useEffect(() => {
    window.dispatchEvent(new Event(show ? "tsap:pwa-bar-on" : "tsap:pwa-bar-off"));
  }, [show]);

  /* The bar is fixed, so the page has to reserve the strip it paints over —
     the same contract the tab bar keeps with --bottom-nav-h: the element
     publishes what it covers and the page reserves that, so a later change to
     the bar's own height cannot silently reopen the gap. The measurement is
     the distance from the viewport bottom to the bar's top edge, because the
     bar sits above the tab bar rather than on the floor. Released when the bar
     is dismissed, installed or unmounted: nothing stays reserved for a bar
     that is no longer on screen. */
  useEffect(() => {
    const el = barRef.current;
    const root = document.documentElement;
    if (!show || !el) {
      root.style.removeProperty("--pwa-bar-reserve");
      return;
    }
    const apply = () => {
      const reserve = Math.ceil(window.innerHeight - el.getBoundingClientRect().top);
      if (reserve > 0) root.style.setProperty("--pwa-bar-reserve", `${reserve}px`);
      else root.style.removeProperty("--pwa-bar-reserve");
    };
    apply();
    const observer = typeof ResizeObserver === "function" ? new ResizeObserver(apply) : null;
    observer?.observe(el);
    window.addEventListener("resize", apply);
    return () => {
      observer?.disconnect();
      window.removeEventListener("resize", apply);
      root.style.removeProperty("--pwa-bar-reserve");
    };
  }, [show]);

  // Escape closes the bar like "Later".
  useEffect(() => {
    if (!show) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") close(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [show]);

  if (installed) return null;
  if (!show) return null;
  const iosMode = isIOS && !promptEvent;

  return (
    <div ref={barRef} data-testid="pwa-install-bar" role="dialog" aria-label={te ? "యాప్ ఇన్‌స్టాల్" : "Install app"} className="pwa-install-bar fixed bottom-36 left-3 right-3 md:bottom-[calc(var(--bottom-nav-h,0px)+1rem)] md:left-auto md:right-4 md:w-[360px] z-40 no-print">
      <div className="pwa-install-card bg-white rounded-2xl border border-gold/40 shadow-brand p-3 flex items-center gap-3 step-slide">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src="/icons/icon-192.png" alt={te ? "మన వివాహ" : "Mana Vivaha"} className="pwa-install-icon w-11 h-11 rounded-xl border border-gold/30" />
        <div className="flex-1 min-w-0">
          <div className="text-[12px] font-bold text-maroon">
            {/* The object of "add" is the app. Without it the Telugu line read as
                putting our marriage on the phone rather than the app. "యాడ్" is
                the owner's word for add and stays. */}
            {te ? "మన వివాహ యాప్‌ను హోమ్ స్క్రీన్‌కు యాడ్ చేయండి" : "Add the Mana Vivaha app to your home screen"}
          </div>
          {iosMode ? (
            <div className="text-[11px] text-gray-600 telugu">
              {te
                ? 'iPhoneలో Share నొక్కి, "Add to Home Screen" ఎంచుకోండి. హోమ్ స్క్రీన్‌పై గుర్తు కనిపిస్తుంది.'
                : 'On iPhone, tap Share, then "Add to Home Screen". A shortcut appears on your home screen.'}
            </div>
          ) : (
            <div className="text-[11px] text-gray-600 telugu">
              {te
                ? "హోమ్ స్క్రీన్‌పై షార్ట్‌కట్ యాడ్ చేసుకోండి; తాజా సంబంధాలు, రిక్వెస్ట్‌ల కోసం ఇంటర్నెట్ అవసరం."
                : "Add a home screen shortcut; live matches and requests need internet."}
            </div>
          )}
        </div>
        <div className="pwa-install-actions flex flex-col gap-1">
          {!iosMode && (
            <button type="button" onClick={install} className="px-3 py-2 rounded-xl maroon-gradient text-white text-[11px] font-bold">{te ? "యాడ్ చేయండి" : "Install"}</button>
          )}
          <button type="button" onClick={close} className="px-3 py-1 text-[10px] text-gray-500">{te ? "తర్వాత" : "Later"}</button>
        </div>
      </div>
    </div>
  );
}

import {useBasePathname} from "@/lib/locale-navigation";
