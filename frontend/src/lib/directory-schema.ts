import { serializeJsonLd } from "./safe-json-ld";

type ListItem = { name: string; url: string };

export function directorySchema({ site, url, language, name, description, items }: {
  site: string;
  url: string;
  language: "te-IN" | "en-IN";
  name: string;
  description: string;
  items?: ListItem[];
}): string {
  // Do not invent vendor listings or breadcrumb trails that neither locale displays.
  const list = items?.length ? {
    "@type": "ItemList",
    "@id": `${url}#list`,
    numberOfItems: items.length,
    itemListElement: items.map((item, index) => ({
      "@type": "ListItem", position: index + 1, name: item.name, url: item.url,
    })),
  } : undefined;
  const page = {
    "@type": "CollectionPage", "@id": `${url}#page`, url, name, description,
    inLanguage: language, isPartOf: { "@id": `${site}/#site` },
    ...(list ? { mainEntity: { "@id": list["@id"] } } : {}),
  };
  return serializeJsonLd({ "@context": "https://schema.org", "@graph": list ? [page, list] : [page] });
}
