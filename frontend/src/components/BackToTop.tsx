"use client";

/**
 * ⬆️ BackToTop — smooth scroll-to-top FAB (shows after 600px).
 * SupportWidget (bottom-right) tho clash avvakunda left side.
 */
import { useEffect, useRef, useState } from "react";

import { useLang } from "@/lib/lang";

export default function BackToTop() {
  const { lang } = useLang();
  const te = lang === "te";
  const pathname = useBasePathname();
  const [show, setShow] = useState(false);
  const btnRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    const onScroll = () => setShow(window.scrollY > 600);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    const root = document.documentElement;
    const el = btnRef.current;
    if (!show || !el) {
      root.style.removeProperty("--back-to-top-reserve");
      return;
    }
    const apply = () => {
      const strip = Math.ceil(window.innerHeight - el.getBoundingClientRect().top);
      if (strip > 0) root.style.setProperty("--back-to-top-reserve", `${strip}px`);
      else root.style.removeProperty("--back-to-top-reserve");
    };
    apply();
    window.addEventListener("resize", apply);
    return () => {
      window.removeEventListener("resize", apply);
      root.style.removeProperty("--back-to-top-reserve");
    };
  }, [show]);

  // 🛡️ R10 — register wizard lo footer buttons tho overlap + distraction vaddhu
  if (pathname?.startsWith("/register")) return null;
  // 🛡️ Control panel is an app shell with its own header. At 1024-1280 this FAB
  // sat on top of Dismiss, Deny Appeal and Refresh in that panel and stole their
  // taps, so it is not rendered there at all. Public pages keep it.
  if (pathname?.startsWith("/control")) return null;
  /* Fixed, and it floats in the same band as the help pill, so it publishes the
     strip it covers (viewport bottom to its own top edge) and the page's bottom
     slot reserves the taller of the two. Before this it sat over the footer's
     copyright line at the end of every desktop page. */
  if (!show) return null;
  return (
    <button type="button"
      ref={btnRef}
      onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })}
      aria-label={te ? "పైకి వెళ్లు" : "Back to top"}
      title={te ? "పైకి వెళ్లు" : "Back to top"}
      className="no-print fixed bottom-6 left-4 z-50 hidden h-11 w-11 items-center justify-center rounded-full maroon-gradient text-white text-lg shadow-xl transition hover:scale-105 lg:flex"
    >
      <svg aria-hidden="true" width="18" height="18" viewBox="0 0 18 18" fill="none" focusable="false"><path d="M9 14.5V3.5M4.5 8 9 3.5 13.5 8" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" /></svg>
    </button>
  );
}

import {useBasePathname} from "@/lib/locale-navigation";
