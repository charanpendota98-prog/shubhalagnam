import { directorySchema } from "@/lib/directory-schema";
import { serializeJsonLd } from "@/lib/safe-json-ld";
import { localeHref, type RouteLocale } from "@/lib/locale-path";
import { getLocalizedPageMetadata } from "@/lib/metadata-i18n";
import { buildSlug, CASTES } from "@/lib/seo-pages";

const SITE = (process.env.SITE_URL || "https://manavivaha.in").replace(/\/$/, "");
type DirectoryPath = "/castes" | "/vendors" | "/bureau";

export default function DirectorySeo({ path, lang }: { path: DirectoryPath; lang: RouteLocale }) {
  const copy = getLocalizedPageMetadata(path, lang);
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
