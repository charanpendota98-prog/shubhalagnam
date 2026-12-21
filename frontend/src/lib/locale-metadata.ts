import type {Metadata} from "next";
import {getLocalizedPageMetadata} from "@/lib/metadata-i18n";
import {localeHref,type RouteLocale} from "@/lib/locale-path";

/**
 * Site-wide social defaults. Next merges page metadata over the layout's, so a
 * page that sets only `openGraph.url` used to drop the layout's image, type and
 * site name, and every page kept the layout's English Twitter title. These are
 * spread first so a route keeps the card unless it sets its own.
 */
const SITE_NAME = "Mana Vivaha (మన వివాహ)";
const DEFAULT_OG_IMAGE = {
  url: "/og-image.png",
  width: 1200,
  height: 630,
  alt: "Mana Vivaha (మన వివాహ) — Telugu Matrimony",
};

/* copyOverride lets a route whose copy depends on live data (the vendor directory has
   listings or it does not) supply the copy it looked up instead of the static entry for
   its path. Everything else about the metadata is unchanged. */
export function translateMetadata(original:Metadata,path:string,lang:RouteLocale,copyOverride?:{title:string;description:string}):Metadata {
 if(path.includes("[")) return original;
 const copy=copyOverride??getLocalizedPageMetadata(path,lang);const canonical=localeHref(path,lang);
 const title=copy?.title;const description=copy?.description;
 return {
  ...original,
  ...(copy?{title:{absolute:copy.title},description:copy.description}:{}),
  alternates:{...original.alternates,canonical,languages:{"te-IN":path,"en-IN":localeHref(path,"en"),"x-default":path}},
  openGraph:{
   type:"website",
   siteName:SITE_NAME,
   ...original.openGraph,
   url:canonical,
   locale:lang==="en"?"en_IN":"te_IN",
   images:original.openGraph?.images ?? [DEFAULT_OG_IMAGE],
   ...(copy?{title:copy.title,description:copy.description}:{}),
  },
  twitter:{
   card:"summary_large_image",
   ...original.twitter,
   images:original.twitter?.images ?? [DEFAULT_OG_IMAGE.url],
   ...(title?{title}:{}),
   ...(description?{description}:{}),
  },
 };
}
export function localeMetadata(path:string,lang:RouteLocale):Metadata{return translateMetadata({},path,lang);}
