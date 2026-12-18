import routes from "./locale-routes.json";
export type RouteLocale = "te" | "en";
export const LOCALE_ROUTES: readonly string[] = routes;
export function baseLocalePath(path:string){return path==="/en"?"/":path.startsWith("/en/")?path.slice(3):path;}
export function hasEnglishRoute(path:string){const base=baseLocalePath(path.split(/[?#]/)[0]);return LOCALE_ROUTES.some(route=>new RegExp("^"+route.split("/").map(x=>x.startsWith("[")?"[^/]+":x.replace(/[.*+?^${}()|[\]\\]/g,"\\$&")).join("/")+"/?$").test(base));}
export function localeHref(path:string,lang:RouteLocale){if(!path.startsWith("/")||path.startsWith("//"))return path;const match=path.match(/^([^?#]*)(.*)$/)!;const base=baseLocalePath(match[1]);return (lang==="en"&&hasEnglishRoute(base)?base==="/"?"/en":`/en${base}`:base)+match[2];}

/** Stateful workflows retain their document, typed values, Files and request/result state.
 * The URL still determines a fresh load; an explicit toggle changes only this document.
 * No secret or photo serialization is needed. Keep both locale variants here.
 */
/* DELETED, not wired: usesInPlaceLanguage() and its IN_PLACE_ROUTES list had no runtime
   call site, and a static list of pages that "repaint in place" is the wrong shape now that
   each page decides for itself - typed input, or a declared result a reload would destroy.
   A reader who found that list would conclude the vendor pages are deliberately in-place
   and stop looking, which is exactly what happened: they were listed here while the switch
   navigated on them. */
