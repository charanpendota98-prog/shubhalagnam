import { serializeJsonLd } from "./safe-json-ld";

/**
 * Structured data for a directory hub (/castes, /vendors, /bureau).
 *
 * These pages carried only the layout's Organization + WebSite graph, so a
 * crawler saw no trail and no list on a page whose whole job is to be a list.
 * The trail names mirror the visible breadcrumbs the page renders.
 */
const SITE = "https://manavivaha.in";

type Crumb = { name: string; item: string };
type ListItem = { name: string; url: string };

export function directorySchema({
  path,
  name,
  description,
  trail,
  items,
}: {
  path: string;
  name: string;
  description: string;
  trail: Crumb[];
  items?: ListItem[];
}): string {
  const url = `${SITE}${path}`;
  const graph: Record<string, unknown>[] = [
    {
      "@type": "CollectionPage",
      "@id": `${url}#page`,
      url,
      name,
      description,
      inLanguage: ["te-IN", "en-IN"],
      isPartOf: { "@id": `${SITE}/#site` },
      breadcrumb: { "@id": `${url}#breadcrumb` },
    },
    {
      "@type": "BreadcrumbList",
      "@id": `${url}#breadcrumb`,
      itemListElement: trail.map((crumb, index) => ({
        "@type": "ListItem",
        position: index + 1,
        name: crumb.name,
        item: crumb.item,
      })),
    },
  ];
  if (items && items.length) {
    graph.push({
      "@type": "ItemList",
      "@id": `${url}#list`,
      name,
      numberOfItems: items.length,
      itemListElement: items.map((item, index) => ({
        "@type": "ListItem",
        position: index + 1,
        name: item.name,
        url: item.url,
      })),
    });
  }
  return serializeJsonLd({ "@context": "https://schema.org", "@graph": graph });
}
