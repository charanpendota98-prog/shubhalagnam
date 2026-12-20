import type { Metadata } from "next";
import {generateMetadata as originalMetadata, pageState} from "@/app/(telugu)/p/[slug]/layout";import {translateMetadata} from "@/lib/locale-metadata";
/**
 * The English 404 states its own title. translateMetadata hands back the Telugu original
 * when the path is not a key in the copy map, which is how an English dead guide served
 * the Telugu "పేజీ కనబడలేదు" over an English document.
 */
export async function generateMetadata(props:{params:Promise<{slug:string}>}): Promise<Metadata> {
  const p=await props.params;
  if ((await pageState(String(p.slug || ""))) === "missing") return { title: "Page not found", alternates: { canonical: null } };
  return translateMetadata(await originalMetadata(props),"/p/"+encodeURIComponent(p.slug),"en");
}
export {default} from "@/app/(telugu)/p/[slug]/layout";
