"use client";
/** Global Telugu ⇄ English preference shared by every client page. */
import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { usePathname } from "next/navigation";

import {baseLocalePath,localeHref,hasEnglishRoute} from "@/lib/locale-path";

/* THE METADATA TABLE IS NOT ON THE FIRST-PAINT PATH ANY MORE.
 *
 * src/lib/metadata-i18n.ts is 24,213 bytes of bilingual title and description copy for 101
 * routes, and it imports articleBySlug from lib/blog, which drags the blog dataset with it. A
 * module's data initialisation counts as executed bytes, so having it in this chunk made the
 * provider look like it ran 92 percent of itself before the hero painted.
 *
 * It is only needed when the language changes or the route changes on the client. On a cold
 * load the server has already rendered the right title, description and og tags for the route
 * group it rendered, so looking them up again re-derives what is already in the document. The
 * import therefore happens on first use, and the switch awaits it BEFORE moving the language so
 * the tab, the lang attribute and the text still change together - the invariant this file
 * already states. A cold load never pays for it; a switch pays one already-warm module fetch. */
type MetadataModule = { getLocalizedPageMetadata: (path: string, lang: Lang) => { title: string; description: string } | undefined };
let metadataModule: MetadataModule | null = null;
let metadataLoading: Promise<MetadataModule> | null = null;
function loadMetadata(): Promise<MetadataModule> {
  if (metadataModule) return Promise.resolve(metadataModule);
  if (!metadataLoading) {
    metadataLoading = import("@/lib/metadata-i18n").then((m) => { metadataModule = m as unknown as MetadataModule; return metadataModule; });
  }
  return metadataLoading;
}
export type Lang = "te" | "en";
const STORE_KEY = "tsap_lang";
/** The cookie is how the SERVER learns the preference, and the server is the only thing
 *  that may act on it: a visitor who prefers English is moved from a Telugu address to
 *  its /en twin before the page is rendered (src/proxy.ts). It never decides what a
 *  given address renders - that is the URL's job, and a stored preference that could
 *  override the address is the defect this cookie now cannot cause. */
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
  var path=location.pathname||"/";
  if(path==="/en"||path.indexOf("/en/")===0)path=path.slice(3)||"/";
  var credential=path.indexOf("/review/")===0&&path.indexOf("/",8)===-1;
  var mustStay=root.dataset.langBusy==="1"||root.dataset.langKeep==="1"||touched||credential;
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

/** The tab, the history entry and the bookmark carry the title, so it is part of the
 *  language and moves in the same call as documentElement.lang and the text.
 *
 *  It used to move one render later, from LocalizedHeadMetadata's effect: the body
 *  would repaint in English, lang would say en-IN, and the title would still be the
 *  Telugu one until React committed and ran the effect. Three things that describe one
 *  document cannot be allowed to disagree for a frame - a member reads the tab, and a
 *  page that says Telugu in the tab while it reads English is the same defect as an
 *  /en address that renders Telugu.
 *
 *  A path with no localized copy of its own (a member profile, a CMS page) keeps the
 *  title the server gave it: those titles are data, not language. */
function applyDocumentTitle(lang: Lang, pathname?: string) {
  try {
    if (!metadataModule) return; // not loaded yet: the server's title is already correct
    const copy = metadataModule.getLocalizedPageMetadata(baseLocalePath(pathname ?? window.location.pathname), lang);
    if (copy) document.title = copy.title;
  } catch { /* no document, nothing to title */ }
}

/** IS THIS ADDRESS A CREDENTIAL RATHER THAN A LOCATOR?
 *
 *  A review link (/review/<token>) is issued to one person and its server counts a read
 *  the first time it sees a given (link, browser) pair. A reviewer with cookies blocked
 *  carries no marker, so every request is a new pair and costs one of the few views the
 *  owner granted. Rewriting the address there - which is a request on the next reload -
 *  would charge that reviewer a read for tapping a language pill.
 *
 *  So on these routes the switch repaints and the address stays exactly as issued, byte
 *  for byte. That is a deliberate exception to "the address and the text must agree": on
 *  a credential the safe behaviour is to preserve it, and the page is not linked, not
 *  crawled and not shared - the token holder arrived by a private link.
 *
 *  Narrow on purpose, and named here so it cannot grow by accident: a referral code
 *  (/r/<code>), a CMS page (/p/<slug>) and the public preview page are locators, meant to
 *  be shared, and their addresses follow the language like every other page. */
const CREDENTIAL_ADDRESS = /^\/review\/[^/]+$/;
function addressIsACredential(pathname: string): boolean {
  try { return CREDENTIAL_ADDRESS.test(baseLocalePath(pathname.split(/[?#]/)[0])); } catch { return false; }
}

/** Rewrite the address of the document the member is already on, without navigating.
 *
 *  This is the case the invariant could not be met without: a page holding typed work
 *  repaints in place rather than reloading (see setLang), so the address would keep
 *  saying Telugu while the page reads English. replaceState moves the address and keeps
 *  everything else - typed values, a chosen file, an upload, a single-use result - where
 *  it is. It is the only way to keep both promises at once.
 *
 *  history.state is passed through untouched: the App Router keeps its own entry state
 *  there, and dropping it breaks back and forward for the rest of the session. */
function moveAddress(lang: Lang) {
  if (addressIsACredential(window.location.pathname)) return;
  try {
    const here = window.location.pathname + window.location.search + window.location.hash;
    const twin = localeHref(window.location.pathname, lang) + window.location.search + window.location.hash;
    if (twin === here) return;
    window.history.replaceState(window.history.state, "", twin);
  } catch { /* an address that cannot be rewritten is still better than a reload */ }
}

type Ctx = { lang: Lang; setLang: (lang: Lang) => void; t: (te: string, en: string) => string };
const LangCtx = createContext<Ctx | null>(null);

function LocalizedHeadMetadata({ lang }: { lang: Lang }) {
  const pathname = usePathname();

  const first = useRef(true);
  useEffect(() => {
    if (!pathname) return;
    /* The first render of a route is the server's: it already wrote this route's title,
       description and og tags for the language it rendered. Re-deriving them on mount is what
       this effect used to do for nothing, and it was what pulled the 24 KB metadata table into
       the first-paint chunk. It runs from here on a language change or a client-side
       navigation, which are the only moments the document can be wrong. */
    if (first.current) { first.current = false; return; }
    let cancelled = false;
    void loadMetadata().then((m) => {
      if (cancelled) return;
      const copy = m.getLocalizedPageMetadata(baseLocalePath(pathname), lang);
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
    }).catch(() => { /* the server's metadata stands */ });
    return () => { cancelled = true; };
  }, [lang, pathname]);

  return null;
}

/** Persist the choice twice: localStorage for this tab's own reads, and a cookie because
 *  the server is what moves a returning English-preferring visitor from a Telugu address
 *  to its /en twin (src/proxy.ts). The address still decides what a page renders. */
function remember(lang: Lang) {
  try { localStorage.setItem(STORE_KEY, lang); } catch { /* storage can be disabled */ }
  try { document.cookie = `${COOKIE_KEY}=${lang}; path=/; max-age=31536000; samesite=lax`; } catch { /* cookies can be disabled */ }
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
   and gets a repaint instead of a navigation. That is the safe direction - it keeps the
   typed work and rewrites the address to match the language it repainted into, rather
   than reloading and losing the work to get the address right. */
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
    applyDocumentTitle(next);
    setLangState(next);
    if (persist) {
      try { localStorage.setItem(STORE_KEY, next); } catch { /* storage may be disabled */ }
    }
  }, []);

  const repaint = useCallback((next: Lang) => {
    /* The title moves in the same commit as the language, which is the rule this file states:
       a tab that says one language over a page that reads another is the defect the switch
       used to cause. So the metadata table is fetched BEFORE the repaint rather than during it.
       It is one already-cached module on any switch after the first, and a cold load never
       reaches this path at all. */
    const go = () => {
      update(next, true);
      window.dispatchEvent(new CustomEvent(EVENT_NAME, { detail: { lang: next } }));
    };
    if (metadataModule) { go(); return; }
    void loadMetadata().then(go).catch(go);
  }, [update]);

  useEffect(() => {
    update(initialLang, false);
    /* THE ADDRESS DECIDES, AND THIS EFFECT NO LONGER ARGUES WITH IT.
       It used to read the mv_lang cookie and force the remembered language onto the
       document in both directions. That is what produced the live defect: /en, which is
       an explicit request for English, was rendered in Telugu (with lang=te-IN) because
       the member had once tapped Telugu, and the reverse left English text at a Telugu
       address. The provider now starts from the language of the route group the server
       rendered, and the only thing a stored preference can still do is move a visitor
       from a Telugu address to its /en twin - one direction, on the server, before
       render (src/proxy.ts). */
  }, [initialLang, update]);

  const setLang = useCallback((next: Lang) => {
    const base = baseLocalePath(window.location.pathname.split(/[?#]/)[0]);
    if(next === "en" && !hasEnglishRoute(base)) return;
    remember(next);
    /* Navigate only when the address can change and there is nothing to lose. A
       pristine page navigates, so the English address is shareable and the language
       is in the URL. A page with typed input repaints in place, so a half-filled form
       is never thrown away - and its address is rewritten to match what it now shows,
       because an address that says Telugu while the page reads English is the defect
       this switch used to cause. */
    const twin = hasEnglishRoute(base);
    /* An upload in flight is held: a navigation aborts the request and the member has to
       pick the file again. The page marks itself busy for the duration rather than the
       switch guessing, because only the upload knows when it has settled. */
    let busy = false;
    try { busy = document.documentElement.dataset.langBusy === "1"; } catch { /* ignore */ }
    /* A credential address is held for the same reason an upload is: navigating there
       spends something the visitor cannot get back. */
    if (!twin || busy || hasUnsavedInput() || holdsUnrecoverableResult() || addressIsACredential(base)) {repaint(next);moveAddress(next);return;}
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
