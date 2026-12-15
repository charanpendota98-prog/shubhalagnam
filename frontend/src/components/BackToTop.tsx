"use client";

/**
 * ⬆️ BackToTop — smooth scroll-to-top FAB (shows after 600px).
 * SupportWidget (bottom-right) tho clash avvakunda left side.
 */
import { useEffect, useState } from "react";

import { useLang } from "@/lib/lang";

export default function BackToTop() {
  const { lang } = useLang();
  const te = lang === "te";
  const pathname = useBasePathname();
  const [show, setShow] = useState(false);

  useEffect(() => {
    const onScroll = () => setShow(window.scrollY > 600);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  // 🛡️ R10 — register wizard lo footer buttons tho overlap + distraction vaddhu
  if (pathname?.startsWith("/register")) return null;
  if (!show) return null;
  return (
    <button type="button"
      onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })}
      aria-label={te ? "పైకి వెళ్లు" : "Back to top"}
      title={te ? "పైకి వెళ్లు" : "Back to top"}
      /* Desktop: bottom-right, stacked above the floating support pill
         (bottom 20px, ~48px tall) so the two never touch, and out of the left
         content column — at the end of a long page the bottom-left placement
         sat over the last filter checkbox on /matches, so a tap aimed at the
         filter scrolled the page to the top instead. Below 1024px this button
         does not render at all (hidden, lg:flex); the tab bar owns that corner. */
      className="no-print fixed bottom-6 left-4 z-50 hidden h-11 w-11 items-center justify-center rounded-full maroon-gradient text-white text-lg shadow-xl transition hover:scale-105 lg:left-auto lg:right-6 lg:bottom-32 lg:flex"
    >
      ⬆️
    </button>
  );
}

import {useBasePathname} from "@/lib/locale-navigation";
