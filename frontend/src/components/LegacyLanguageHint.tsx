"use client";
import {useCallback,useEffect,useState} from "react";
import {usePathname} from "next/navigation";
import {localeHref,hasEnglishRoute,usesInPlaceLanguage} from "@/lib/locale-path";
import {useLang} from "@/lib/lang";

const STORE_KEY="tsap_lang";
const DISMISS_KEY="mv-language-hint-dismissed";
const LANGUAGE_EVENT="manavivaha:language";

/**
 * In-flow strip only: never overlay the page, change its locale or redirect its URL.
 * It sits in the document flow above the page's first section, so it can never cover a
 * control, and it scrolls out of view with the page instead of collapsing its own space
 * mid-scroll. Visibility is recomputed whenever the language changes, so an explicit Telugu
 * choice removes the strip on the next paint instead of leaving a stale English offer.
 */
export default function LegacyLanguageHint() {
 const path=usePathname() || "/";
 const {lang,setLang}=useLang();const te=lang==="te";
 const [show,setShow]=useState(false);
 const compute=useCallback(()=>{
  try {setShow(!path.startsWith("/en") && hasEnglishRoute(path) && localStorage.getItem(STORE_KEY)==="en" && sessionStorage.getItem(DISMISS_KEY)!=="1");} catch {setShow(false);}
 },[path]);
 useEffect(()=>{
  compute();
  window.addEventListener(LANGUAGE_EVENT,compute);
  window.addEventListener("storage",compute);
  return ()=>{window.removeEventListener(LANGUAGE_EVENT,compute);window.removeEventListener("storage",compute);};
 },[compute,lang]);
 if(!show || lang === "en")return null;
 const dismiss=()=>{setShow(false);try{sessionStorage.setItem(DISMISS_KEY,"1");}catch{}};
 return <div className="mx-auto w-full max-w-6xl px-4 pt-3"><aside aria-label={te ? "భాష ఎంపిక" : "Language preference"} className="flex items-center justify-between gap-3 rounded-xl border border-maroon/20 bg-white px-3 text-[13px] shadow-sm"><a href={localeHref(path,"en")} onClick={event=>{if(usesInPlaceLanguage(path)){event.preventDefault();setLang("en");}}} className="min-w-0 flex-1 py-2 font-semibold text-maroon underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-maroon">View in English</a><button type="button" aria-label={te ? "భాష సజెషన్‌ను క్లోజ్ చేయండి" : "Dismiss language suggestion"} onClick={dismiss} className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-lg text-maroon/70 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-maroon">✕</button></aside></div>;
}
