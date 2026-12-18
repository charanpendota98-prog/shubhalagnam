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

/* A field is unsaved when its value DIFFERS FROM WHAT IT STARTED AS, not when it is
   non-empty. The difference matters: /vendors/campaign opens with level "district" and
   days 7, and every page that ships a pre-filled select looked like it held unsaved work
   before the visitor had touched anything - so the switch repainted instead of navigating
   and the member's address bar kept the old language. The initial values are recorded on
   first observation, before any script can change them, and compared on every call. */
const initialFieldValues = new WeakMap<HTMLElement, string>();

/* THE MEMBER'S OWN INPUT IS THE AUTHORITY, not a comparison.
   A select whose value React sets after hydration differs from the value it had when it
   was inserted, so a baseline comparison reads it as an edit forever - /safety at 1280
   showed exactly that, an empty category at domcontentloaded and a hydrated one after.
   A field is now unsaved when it has received a TRUSTED input or change event - a real
   keystroke or selection - and its value differs from the one it started with. A value
   React writes never fires a trusted event, so programmatic changes can never mark a
   field dirty, and the order in which anything is captured stops mattering. */
const userTouchedNodes = new WeakSet<HTMLElement>();
const userTouchedKeys = new Set<string>();

/* Keyed by the field's IDENTITY as well as by the node. A re-render can replace the node
   under a member who has already typed - the /me preferences panel does exactly that when
   a note appears above the field - and a node-keyed record forgets them, so the field
   reads clean, the switch navigates, and their selection is replaced by the stored value.
   The key is computed at the moment of the check, which is BEFORE the language changes,
   so a language-dependent aria-label is the same string on both sides. */
function fieldKey(el: HTMLElement): string {
  const anyEl = el as HTMLInputElement;
  const id = anyEl.id || "";
  const name = anyEl.name || "";
  const aria = el.getAttribute("aria-label") || "";
  /* The visible label counts too: a control named by a <label for> or by wrapping has no
     id, name or aria-label of its own, and the home search selects are exactly that - the
     name Playwright resolves for them comes from the label, so a key built from attributes
     alone was empty and those fields were remembered only by node. */
  const labelled = (el as HTMLInputElement).labels?.[0]?.textContent?.trim() || "";
  const tag = el.tagName.toLowerCase();
  if (id) return `${tag}#${id}`;
  if (name) return `${tag}[name=${name}]`;
  if (aria) return `${tag}[aria=${aria}]`;
  if (labelled) return `${tag}[label=${labelled}]`;
  return "";
}

function noteTrustedInput(event: Event) {
  if (!event.isTrusted) return;
  const el = event.target;
  if (!(el instanceof HTMLElement)) return;
  const tag = el.tagName.toLowerCase();
  if (tag !== "input" && tag !== "textarea" && tag !== "select") return;
  userTouchedNodes.add(el);
  const key = fieldKey(el);
  if (key) userTouchedKeys.add(key);
}

function isDirty(el: HTMLElement): boolean {
  const tag = el.tagName.toLowerCase();
  if (tag === "input") {
    const input = el as HTMLInputElement;
    const type = (input.type || "text").toLowerCase();
    if (type === "hidden" || type === "submit" || type === "button" || type === "reset") return false;
    if (type === "file") return (input.files?.length ?? 0) > 0;
    if (type === "checkbox" || type === "radio") return input.checked !== (el as any).mvInitCheckedValue;
  }
  const key = fieldKey(el);
  if (key && userTouchedKeys.has(key)) return true;
  if (!userTouchedNodes.has(el)) return false;
  const current = (el as HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement).value ?? "";
  const initial = initialFieldValues.get(el);
  if (initial === undefined) return current.trim().length > 0;
  return current !== initial;
}

/* The baseline has to be taken BEFORE the member can type, or the first sighting is the
   edit and the guard believes an edit is the default - the same bug inverted. So every
   field on the page is recorded when the provider mounts, and a field that appears later
   (a panel opening, a form swapping) is recorded the moment it is added, not when it is
   first compared. */
function primeField(el: Element) {
  if (!(el instanceof HTMLElement)) return;
  const tag = el.tagName.toLowerCase();
  if (tag !== "input" && tag !== "textarea" && tag !== "select") return;
  if (!initialFieldValues.has(el)) {
    initialFieldValues.set(el, (el as HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement).value ?? "");
    if (tag === "input") {
      const input = el as HTMLInputElement;
      (el as any).mvInitCheckedValue = input.checked;
      (el as any).mvInitChecked = true;
    }
  }
}

function primeAllFields(root: ParentNode = document) {
  try { root.querySelectorAll("input, textarea, select").forEach(primeField); } catch { /* ignore */ }
}

function hasUnsavedInput(): boolean {
  try {
    const fields = Array.from(document.querySelectorAll<HTMLElement>("input, textarea, select"));
    /* Anything not yet recorded is recorded now and treated as clean: it appeared after the
       observer could see it, and refusing to navigate on a field nobody has touched is the
       behaviour this commit exists to remove. */
    fields.forEach(primeField);
    return fields.some(isDirty);
  } catch { return true; }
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
    const onInput = (e: Event) => noteTrustedInput(e);
    document.addEventListener("input", onInput, true);
    document.addEventListener("change", onInput, true);
    primeAllFields();
    let observer: MutationObserver | null = null;
    try {
      observer = new MutationObserver((records) => {
        for (const r of records) r.addedNodes.forEach((n) => {
          if (n instanceof HTMLElement) { primeField(n); primeAllFields(n); }
        });
      });
      observer.observe(document.body, { childList: true, subtree: true });
    } catch { /* no observer means later fields are primed on first comparison */ }
    return () => {
      document.removeEventListener("input", onInput, true);
      document.removeEventListener("change", onInput, true);
      try { observer?.disconnect(); } catch { /* ignore */ }
    };
  }, []);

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
    if (!twin || hasUnsavedInput() || holdsUnrecoverableResult()) {repaint(next);return;}
    const target=localeHref(window.location.pathname,next)+window.location.search+window.location.hash;
    if (target!==window.location.pathname+window.location.search+window.location.hash) {window.location.assign(target);return;}
    repaint(next);
  }, [update]);

  const value = useMemo<Ctx>(() => ({
    lang,
    setLang,
    t: (te, en) => (lang === "te" ? te : en),
  }), [lang, setLang]);

  return (
    <LangCtx.Provider value={value}>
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
