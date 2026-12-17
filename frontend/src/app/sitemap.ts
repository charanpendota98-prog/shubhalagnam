import type { MetadataRoute } from "next";
import { allSeoSlugs, districtSeoSlugs } from "@/lib/seo-pages";
import { BLOG_ARTICLES } from "@/lib/blog";

const SITE = process.env.SITE_URL || "https://manavivaha.in";

export default function sitemap(): MetadataRoute.Sitemap {
  // Deterministic content revision timestamp so crawlers are not misled by per-request Date() churn (MV-017).
  const now = new Date("2026-11-13T00:00:00.000Z");
  // Set this to the date the /channels copy change actually deploys, not the date the patch
  // was cut: a lastmod a day or two early is the churn MV-017 exists to prevent. The deploy
  // step owns this value. Routes without an entry here keep the baseline date above.
  const CHANNELS_COPY_REVISED = "2026-12-17T00:00:00.000Z";
  const routes: { path: string; priority: number; freq: MetadataRoute.Sitemap[number]["changeFrequency"]; updated?: string }[] = [
    { path: "/", priority: 1.0, freq: "daily" },
    { path: "/about", priority: 0.7, freq: "monthly" },
    { path: "/register", priority: 0.95, freq: "weekly" },
    { path: "/pricing", priority: 0.95, freq: "weekly" },
    { path: "/channels", priority: 0.9, freq: "daily", updated: CHANNELS_COPY_REVISED },
    { path: "/verify", priority: 0.8, freq: "monthly" },
    { path: "/terms", priority: 0.4, freq: "yearly" },
    { path: "/privacy", priority: 0.4, freq: "yearly" },
    { path: "/refund", priority: 0.5, freq: "monthly" },
    // Dynamic search results and member dashboards stay out of the sitemap;
    // only public guides and editorial pages are discovery destinations.

    { path: "/referral", priority: 0.85, freq: "weekly" },
    { path: "/referral/register", priority: 0.6, freq: "monthly" },
    { path: "/vendors", priority: 0.85, freq: "daily" },
    { path: "/vendors/register", priority: 0.7, freq: "weekly" },
    { path: "/bureau", priority: 0.6, freq: "monthly" },
    { path: "/castes", priority: 0.9, freq: "weekly" },
    { path: "/blog", priority: 0.85, freq: "weekly" },
    { path: "/biodata", priority: 0.8, freq: "monthly" },
    { path: "/compare", priority: 0.7, freq: "monthly" },
    { path: "/districts", priority: 0.8, freq: "weekly" },
    { path: "/lagna-patrika", priority: 0.8, freq: "monthly" },
    { path: "/muhurtham", priority: 0.8, freq: "weekly" },
    { path: "/pelli-choopulu", priority: 0.75, freq: "monthly" },
    { path: "/porutham", priority: 0.75, freq: "monthly" },
    { path: "/safety", priority: 0.7, freq: "monthly" },
    { path: "/second-marriage", priority: 0.8, freq: "weekly" },
    { path: "/spotlight", priority: 0.6, freq: "weekly" },
    { path: "/stories", priority: 0.7, freq: "weekly" },
  ];

  const base = routes.map((r) => ({
    url: `${SITE}${r.path}`,
    lastModified: r.updated ? new Date(r.updated) : now,
    changeFrequency: r.freq,
    priority: r.priority,
  }));

  // 🔎 Programmatic SEO — caste × role × district landing pages (Google free traffic engine)
  const seo = allSeoSlugs().map((slug) => ({
    url: `${SITE}/castes/${slug}`,
    lastModified: now,
    changeFrequency: "weekly" as const,
    priority: 0.7,
  }));

  // The same pages narrowed to a district. They exist for every community and
  // are linked from each community page; the sitemap lists them for the
  // communities with the most demand so crawling starts where it pays off.
  const districtSeo = districtSeoSlugs(8).map((slug) => ({
    url: `${SITE}/castes/${slug}`,
    lastModified: now,
    changeFrequency: "weekly" as const,
    priority: 0.55,
  }));

  const blog = BLOG_ARTICLES.map((article) => ({
    url: `${SITE}/blog/${article.slug}`,
    lastModified: new Date(article.updated),
    changeFrequency: "monthly" as const,
    priority: 0.78,
  }));

  const all=[...base,...seo,...districtSeo,...blog];
  const languages=(url:string)=>({"te-IN":url,"en-IN":url===`${SITE}/`?`${SITE}/en`:url.replace(SITE,`${SITE}/en`),"x-default":url});
  return all.flatMap(row=>[{...row,alternates:{languages:languages(row.url)}},{...row,url:languages(row.url)["en-IN"],alternates:{languages:languages(row.url)}}]);
}
