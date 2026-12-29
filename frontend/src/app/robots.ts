import type { MetadataRoute } from "next";

const SITE = process.env.SITE_URL || "https://manavivaha.in";

export default function robots(): MetadataRoute.Robots {
  return {
    rules: [
      {
        userAgent: "*",
        allow: "/",
        // Restricted routes are blocked. Public member/search pages declare noindex
        // in metadata so compliant crawlers can see that instruction.
        //
        // /me, /requests, /saved-searches and /shortlist are member-only shells: an
        // anonymous request is answered 200 with the signed-out prompt or an empty
        // dashboard, never with member data. They are listed here so a compliant
        // crawler stops spending requests on a wall. Member data itself sits behind
        // /api/, which is already disallowed, so nothing indexable is lost: every one
        // of them declares noindex and none is in the sitemap.
        //
        // Deliberately NOT listed, so nobody "fixes" these later:
        //   /matches, /public-preview  public shells; results sit behind /api/, and the
        //                              preview page exists to be opened by someone who
        //                              is not a member.
        //   /register, /login          public pages; register is in the sitemap.
        //   /account-closed            serves 404 anonymously, which is a stronger
        //                              signal to a crawler than a disallow.
        disallow: [
          "/admin", "/admin/photos", "/control", "/owner", "/growth", "/review",
          "/en/admin", "/en/control", "/en/owner", "/en/growth", "/en/review", "/api/",
          "/me", "/en/me", "/requests", "/en/requests",
          "/saved-searches", "/en/saved-searches", "/shortlist", "/en/shortlist",
        ],
      },
    ],
    sitemap: `${SITE}/sitemap.xml`,
    host: SITE,
  };
}
