import type { MetadataRoute } from "next";

const SITE = process.env.SITE_URL || "https://manavivaha.in";

/** Same reason as sitemap.ts: a robots document baked wrong is served for the life of the
 *  deployment unless it declares a window. It is tiny, so an hour costs nothing. */
export const revalidate = 3600;

export default function robots(): MetadataRoute.Robots {
  return {
    rules: [
      {
        userAgent: "*",
        allow: "/",
        // Restricted routes are blocked. Public member/search pages declare noindex
        // in metadata so compliant crawlers can see that instruction.
        disallow: ["/admin", "/admin/photos", "/control", "/owner", "/growth", "/review", "/en/admin", "/en/control", "/en/owner", "/en/growth", "/en/review", "/api/"],
      },
    ],
    sitemap: `${SITE}/sitemap.xml`,
    host: SITE,
  };
}
