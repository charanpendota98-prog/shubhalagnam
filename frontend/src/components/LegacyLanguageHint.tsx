"use client";
import {useEffect,useState} from "react";
import {usePathname} from "next/navigation";
import {localeHref,hasEnglishRoute,usesInPlaceLanguage} from "@/lib/locale-path";
import {useLang} from "@/lib/lang";

/** Overlay only: never hide the page, change its locale or redirect its URL. */
export default function LegacyLanguageHint() {
 const path=usePathname() || "/";
 const {lang,setLang}=useLang();const te=lang==="te";
 const [show,setShow]=useState(false);
 useEffect(()=>{
  try {setShow(!path.startsWith("/en") && hasEnglishRoute(path) && localStorage.getItem("tsap_lang")==="en" && sessionStorage.getItem("mv-language-hint-dismissed")!=="1");} catch {setShow(false);}
 },[path]);
 useEffect(()=>{
  if(!show)return;
  const onScroll=()=>{if(window.scrollY>80){setShow(false);try{sessionStorage.setItem("mv-language-hint-dismissed","1");}catch{}}};
  onScroll(); // restored scroll position or anchor landing: no scroll event fires on mount
  window.addEventListener("scroll",onScroll,{passive:true});
  return ()=>window.removeEventListener("scroll",onScroll);
 },[show]);
 if(!show || lang === "en")return null;
 const dismiss=()=>{setShow(false);try{sessionStorage.setItem("mv-language-hint-dismissed","1");}catch{}};
 return <aside aria-label={te ? "భాష ఎంపిక" : "Language preference"} className="fixed bottom-[calc(4.2rem+env(safe-area-inset-bottom))] lg:bottom-20 left-3 z-40 max-w-[calc(100vw-1.5rem)] rounded-xl border border-maroon/20 bg-white pl-3 text-[13px] shadow-md flex items-center gap-1"><a href={localeHref(path,"en")} onClick={event=>{if(usesInPlaceLanguage(path)){event.preventDefault();setLang("en");}}} className="font-semibold text-maroon underline">View in English</a><button type="button" aria-label={te ? "భాష సజెషన్‌ను క్లోజ్ చేయండి" : "Dismiss language suggestion"} onClick={dismiss} className="min-h-11 min-w-11 rounded-lg">✕</button></aside>;
}
