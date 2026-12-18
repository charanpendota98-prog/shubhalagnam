"use client";
/** Global Telugu ⇄ English preference shared by every client page. */
import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { usePathname } from "next/navigation";
import { getLocalizedPageMetadata } from "@/lib/metadata-i18n";

import {baseLocalePath,localeHref,hasEnglishRoute} from "@/lib/locale-path";
export type Lang = "te" | "en";
const STORE_KEY = "tsap_lang";
/** The cookie is what makes a language choice survive a reload even on a page that
 *  repainted in place instead of navigating. The URL is the address; the cookie is
 *  the memory. Both are written on every toggle. */
const COOKIE_KEY = "mv_lang";
const EVENT_NAME = "manavivaha:language";

/**
 * THE FIRST TAP ON THE PILL USED TO BE LOST.
 *
 * The pill is server-rendered markup whose buttons carry a React onClick and nothing
 * else, so until the client tree hydrates a tap lands on a button nobody is listening
 * to. The DOM delivered the click and the button took focus - so it looked handled -
 * and the language did not change; the second tap always worked. Measured on /about at
 * 390 with no settle: 3 of 4 first taps dead, 0 of 4 dead with an 800ms settle, 0 of 4
 * dead at 1280. Roughly half of first taps on every page, in the first second.
 *
 * So the server also renders this: a capture-phase listener that acts on the same rules
 * setLang acts on, using only what it can read without React.
 *
 *  - Nothing to lose (no upload in flight, no unrecoverable result on the page, nothing
 *    typed): follow the URL the server already computed, exactly as setLang would.
 *  - Something to lose: queue the choice and let the provider apply it the moment it
 *    mounts. Slower than a tap that works, and still not a tap that vanishes.
 *
 * It removes itself when the provider mounts, so React owns the pill afterwards.
 */
const EARLY_PILL_SCRIPT = `(function(){try{
if(window.__mvLangEarly)return;
var touched=false;
function note(){touched=true;}
document.addEventListener("input",note,true);
document.addEventListener("change",note,true);
function go(e){
  var el=e.target;
  var b=el&&el.closest?el.closest(".lang-toggle button[data-href]"):null;
  if(!b)return;
  var lang=b.getAttribute("data-lang");
  if(lang!=="te"&&lang!=="en")return;
  e.preventDefault();
  e.stopPropagation();
  var root=document.documentElement;
  var mustStay=root.dataset.langBusy==="1"||root.dataset.langKeep==="1"||touched;
  if(mustStay){window.__mvLangPending=lang;return;}
  try{localStorage.setItem("tsap_lang",lang);}catch(_){}
  try{document.cookie="mv_lang="+lang+"; path=/; max-age=31536000; samesite=lax";}catch(_){}
  var href=b.getAttribute("data-href");
  if(href){window.location.assign(href);return;}
  window.__mvLangPending=lang;
}
document.addEventListener("click",go,true);
window.__mvLangEarly=function(){
  document.removeEventListener("click",go,true);
  document.removeEventListener("input",note,true);
  document.removeEventListener("change",note,true);
  delete window.__mvLangEarly;
};
}catch(_){}})();`;

let currentLang: Lang = "te";
export function getLang(): Lang { return currentLang; }

function applyDocumentLanguage(lang: Lang) {
  currentLang = lang;
  const root = document.documentElement;
  root.lang = lang === "te" ? "te-IN" : "en-IN";
  root.dir = "ltr";
  root.dataset.lang = lang;
}

type Ctx = { lang: Lang; setLang: (lang: Lang) => void; t: (te: string, en: string) => string };
const LangCtx = createContext<Ctx | null>(null);

function LocalizedHeadMetadata({ lang }: { lang: Lang }) {
  const pathname = usePathname();

  useEffect(() => {
    if (!pathname) return;
    const copy = getLocalizedPageMetadata(baseLocalePath(pathname), lang);
    if (!copy) return; // Preserve profile-specific and other server-generated metadata.

    document.title = copy.title;
    const setMeta = (attribute: "name" | "property", key: string, content: string) => {
      let element = document.head.querySelector<HTMLMetaElement>(`meta[${attribute}="${key}"]`);
      if (!element) {
        element = document.createElement("meta");
        element.setAttribute(attribute, key);
        document.head.appendChild(element);
      }
      element.content = content;
    };
    setMeta("name", "description", copy.description);
    setMeta("property", "og:title", copy.title);
    setMeta("property", "og:description", copy.description);
    setMeta("property", "og:locale", lang === "en" ? "en_IN" : "te_IN");
    setMeta("name", "twitter:title", copy.title);
    setMeta("name", "twitter:description", copy.description);
  }, [lang, pathname]);

  return null;
}

/** Persist the choice twice: localStorage for this tab's own reads, and a cookie so a
 *  reload can restore it even when the switch did not navigate. */
function remember(lang: Lang) {
  try { localStorage.setItem(STORE_KEY, lang); } catch { /* storage can be disabled */ }
  try { document.cookie = `${COOKIE_KEY}=${lang}; path=/; max-age=31536000; samesite=lax`; } catch { /* cookies can be disabled */ }
}

function storedLang(): Lang | null {
  try {
    const hit = document.cookie.split(";").map((part) => part.trim()).find((part) => part.startsWith(`${COOKIE_KEY}=`));
    if (hit) {
      const value = hit.split("=")[1];
      if (value === "te" || value === "en") return value;
    }
  } catch { /* cookies can be disabled */ }
  return null;
}

/** Is there typed work on this page that a navigation would destroy?
 *
 *  Deliberately conservative: a text-like field holding a non-empty value, a checked
 *  consent-style box the visitor ticked, a chosen file, or a textarea with anything in
 *  it. A search box with a query counts, because losing it is the same surprise. It is
 *  better to repaint when we did not need to than to discard a form. */
/** Does this page hold a result a navigation would destroy for good?
 *
 *  Not a list of routes, and deliberately not a classification: a page declares it by
 *  setting data-lang-keep on <html> once it is holding something that cannot be
 *  re-obtained. The contact-resolve page is the case that forced this - it reads a
 *  single-use token from the URL fragment on mount and strips the fragment, so a
 *  navigation consumes the only thing the member came for and leaves them on a page
 *  saying their link is invalid.
 *
 *  The question a page answers by setting it: would navigating away lose a result that
 *  cannot be fetched again? A new page answers it by reading itself, not by being added
 *  to a list here. */
function holdsUnrecoverableResult(): boolean {
  try {
    return document.documentElement.dataset.langKeep === "1";
  } catch { return false; }
}

/* THE MEMBER HAS DONE SOMETHING A RELOAD WOULD DESTROY: one flag on the document, set by
   the first trusted input or change anywhere on the page. That is the whole rule, and it
   replaced three attempts at naming the field - a value baseline, a DOM node, an identity
   key - each of which was wrong in a different way: the baseline could be captured after
   the change, a node can be replaced by a re-render, and a key built from attributes is
   empty for a control named by its label. None of those can lose a member here, because
   nothing is stored per field.

   What it gives up: a member who types and then clears the field still counts as touched
   and gets a repaint instead of a navigation. That is the safe direction - it keeps a URL
   that holds the old language rather than losing work that cannot come back. */
let documentTouched = false;

function noteTrustedInput(event: Event) {
  if (event.isTrusted) documentTouched = true;
}

/* Attached when this module loads, NOT in an effect. An effect runs after hydration, and a
   member - or a test - can act in the gap: the gate showed a select changed before the
   provider mounted, the flag never set, and the switch navigating away from the choice.
   A module-scope listener is live as soon as the bundle runs, which is the earliest moment
   any script on the page could have handled the same event. */
if (typeof document !== "undefined") {
  document.addEventListener("input", noteTrustedInput, true);
  document.addEventListener("change", noteTrustedInput, true);
}

function hasUnsavedInput(): boolean {
  return documentTouched;
}

export function LangProvider({ children, initialLang = "te" }: { children: React.ReactNode; initialLang?: Lang }) {
  const [lang, setLangState] = useState<Lang>(initialLang);

  const update = useCallback((next: Lang, persist: boolean) => {
    applyDocumentLanguage(next);
    setLangState(next);
    if (persist) {
      try { localStorage.setItem(STORE_KEY, next); } catch { /* storage may be disabled */ }
    }
  }, []);

  const repaint = useCallback((next: Lang) => {
    update(next, true);
    window.dispatchEvent(new CustomEvent(EVENT_NAME, { detail: { lang: next } }));
  }, [update]);

  useEffect(() => {
    update(initialLang, false);
    /* The URL decides first. Where it does not say, the cookie does: a visitor who chose
       English on a page that repainted in place must not be dropped back into Telugu by
       a reload. Only a route with an /en twin is eligible, because the others have no
       English address to be on. */
    /* Both directions, or the choice evaporates. A member on /en who taps Telugu repaints
       in place and stays on the /en address; on reload this effect used to look at the URL,
       see /en, and serve English - accepting the choice and then discarding it, which is
       worse than never offering the switch. Remembered language now wins over the URL
       prefix whichever way the two disagree, and only a route with an /en twin moves. */
    const remembered = storedLang();
    const path = window.location.pathname;
    const base = baseLocalePath(path);
    const hasTwin = hasEnglishRoute(base);
    if (remembered === "en" && !path.startsWith("/en") && hasTwin) {
      update("en", false);
      window.dispatchEvent(new CustomEvent(EVENT_NAME, { detail: { lang: "en" } }));
    } else if (remembered === "te" && path.startsWith("/en") && hasTwin) {
      update("te", false);
      window.dispatchEvent(new CustomEvent(EVENT_NAME, { detail: { lang: "te" } }));
    }
  }, [initialLang, update]);

  const setLang = useCallback((next: Lang) => {
    const base = baseLocalePath(window.location.pathname.split(/[?#]/)[0]);
    if(next === "en" && !hasEnglishRoute(base)) return;
    remember(next);
    /* Navigate only when the address can change and there is nothing to lose. A
       pristine page navigates, so the English address is shareable and the language
       is in the URL. A page with typed input repaints in place, so a half-filled form
       is never thrown away; the cookie still carries the choice across a reload. */
    const twin = hasEnglishRoute(base);
    /* An upload in flight is held: a navigation aborts the request and the member has to
       pick the file again. The page marks itself busy for the duration rather than the
       switch guessing, because only the upload knows when it has settled. */
    let busy = false;
    try { busy = document.documentElement.dataset.langBusy === "1"; } catch { /* ignore */ }
    if (!twin || busy || hasUnsavedInput() || holdsUnrecoverableResult()) {repaint(next);return;}
    const target=localeHref(window.location.pathname,next)+window.location.search+window.location.hash;
    if (target!==window.location.pathname+window.location.search+window.location.hash) {window.location.assign(target);return;}
    repaint(next);
  }, [update]);

  /* The pill's stand-in has done its job the moment this mounts: from here the
     handler above is attached, and two handlers on one tap would navigate and repaint
     at once. A choice queued while the page was still holding something is applied
     now, through the same setLang, so it obeys the same rules. */
  useEffect(() => {
    const host = window as unknown as { __mvLangEarly?: () => void; __mvLangPending?: Lang };
    const pending = host.__mvLangPending;
    if (typeof host.__mvLangEarly === "function") host.__mvLangEarly();
    delete host.__mvLangPending;
    if (pending === "te" || pending === "en") setLang(pending);
  }, [setLang]);

  const value = useMemo<Ctx>(() => ({
    lang,
    setLang,
    t: (te, en) => (lang === "te" ? te : en),
  }), [lang, setLang]);

  return (
    <LangCtx.Provider value={value}>
      <script id="lang-pill-early" dangerouslySetInnerHTML={{ __html: EARLY_PILL_SCRIPT }} />
      {children}
      <LocalizedHeadMetadata lang={lang} />
    </LangCtx.Provider>
  );
}

export function useLang(): Ctx {
  const value = useContext(LangCtx);
  if (!value) throw new Error("useLang must be used inside LangProvider");
  return value;
}

export function T({ te, en, className = "" }: { te: string; en: string; className?: string }) {
  const { lang } = useLang();
  return <span className={className} lang={lang === "te" ? "te-IN" : "en-IN"}>{lang === "te" ? te : en}</span>;
}

export function LangToggle({ compact = false }: { compact?: boolean }) {
  const { lang, setLang } = useLang();
  const path=usePathname() || "/";
  if(!hasEnglishRoute(path)) return null;
  return (
    <div
      className={`lang-toggle ${compact ? "lang-toggle--compact" : ""}`}
      role="group"
      aria-label={lang === "te" ? "భాషను ఎంచుకోండి" : "Choose language"}
    >
      {(["te", "en"] as Lang[]).map((option) => {
        const selected = lang === option;
        const label = option === "te" ? "తెలుగు" : "English";
        return (
          <button
            key={option}
            type="button"
            onClick={() => setLang(option)}
            data-href={selected ? undefined : localeHref(path, option)}
            data-lang={option}
            aria-pressed={selected}
            aria-label={option === "te" ? "తెలుగులో చూపించండి" : "Show in English"}
            lang={option === "te" ? "te-IN" : "en-IN"}
            className={selected ? "is-selected" : ""}
          >
            {label}
          </button>
        );
      })}
    </div>
  );
}
