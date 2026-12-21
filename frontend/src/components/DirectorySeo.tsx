import { directorySchema } from "@/lib/directory-schema";
import { serializeJsonLd } from "@/lib/safe-json-ld";
import { localeHref, type RouteLocale } from "@/lib/locale-path";
import { getLocalizedPageMetadata } from "@/lib/metadata-i18n";
import { vendorListingCount } from "@/lib/vendor-count";
import { buildSlug, CASTES } from "@/lib/seo-pages";

const SITE = (process.env.SITE_URL || "https://manavivaha.in").replace(/\/$/, "");
type DirectoryPath = "/castes" | "/vendors" | "/bureau";

export default async function DirectorySeo({ path, lang }: { path: DirectoryPath; lang: RouteLocale }) {
  /* The structured data must describe the page that is served, not the page the copy
     was written for. /vendors with no listings carries the empty-state copy, the same
     one its meta description uses, so the head and the body cannot disagree. Read here
     rather than passed in, so no page body has to change to keep this honest. */
  const empty = path === "/vendors" && (await vendorListingCount()) === 0;
  const copy = getLocalizedPageMetadata(empty ? "/vendors/empty" : path, lang);
  if (!copy) return null;
  const href = (value: string) => `${SITE}${localeHref(value, lang)}`;
  const items = path === "/castes" ? CASTES.flatMap(({key, name}) => [
    { name: `${name} ${lang === "te" ? "వధువులు" : "Brides"}`, url: href(`/castes/${buildSlug(key, "bride")}`) },
    { name: `${name} ${lang === "te" ? "వరులు" : "Grooms"}`, url: href(`/castes/${buildSlug(key, "groom")}`) },
  ]) : undefined;
  const schema = directorySchema({
    site: SITE, url: href(path), language: lang === "te" ? "te-IN" : "en-IN",
    name: copy.title, description: copy.description, items,
  });
  return <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: serializeJsonLd(schema) }} />;
}
