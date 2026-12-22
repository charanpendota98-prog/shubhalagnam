import {execFileSync} from "node:child_process";
import {readdirSync, statSync} from "node:fs";
import {dirname, join} from "node:path";
import {fileURLToPath} from "node:url";
import {renamedSlugs} from "./src/lib/public-slugs.mjs";

/**
 * The release this build actually came from, baked in at build time.
 *
 * /healthz used to read RELEASE_ID from the process environment, which is set when
 * the release starts rather than when it is built. On 16 December the field said
 * 18a5d61e while the build serving traffic was LaJAAY-rhDqOY8A6TY_uG, so the one
 * value a verifier might trust to fingerprint a release was the one that could
 * drift. Deriving it here means it travels inside the artifact, next to BUILD_ID,
 * and cannot disagree with what is running.
 */
function buildReleaseId() {
  const explicit = (process.env.RELEASE_ID || "").trim();
  if (explicit) return explicit;
  try {
    return execFileSync("git", ["rev-parse", "--short=8", "HEAD"], {encoding: "utf8"}).trim();
  } catch {
    return "";
  }
}

const releaseId = buildReleaseId();

const appDir = join(dirname(fileURLToPath(import.meta.url)), "src", "app");
const ACCOUNT_ROUTES = new Set(["/me", "/requests", "/en/me", "/en/requests"]);
const publicPageRoutes = pageRoutes(appDir).filter((route) => !ACCOUNT_ROUTES.has(route));

/**
 * The page routes that cannot answer a 404, and so may keep the public cache.
 *
 * A route with a dynamic segment (`/vendors/:id`, `/blog/:slug`, `/search/:id`) renders
 * the not-found panel for an id it cannot resolve, and `headers()` matches request paths
 * rather than responses: a public rule on such a route also caches its misses, so a
 * shared cache may keep answering "this vendor does not exist" for ten minutes after the
 * listing goes live. Next's own default for a dynamic page is stricter than this config
 * was - `private, no-cache, no-store, max-age=0, must-revalidate` for a revalidate of 0,
 * set on the dynamic and not-found paths (server/lib/cache-control.js:13-19,
 * server/base-server.js:1516, :1565, :1972) - so leaving these routes without a public
 * rule restores the framework's answer instead of overriding it. They fall through to
 * the `/:missing+` no-store rule below, which is correct for both the hit and the miss.
 *
 * Measured before this change on the live site: `/pricing` 200 and
 * `/vendors/this-does-not-exist-zz9` 404 both carried the same public header. The static
 * routes below still carry it, because a prerendered page has no id to fail to resolve.
 */
const cacheablePageRoutes = publicPageRoutes.filter((route) => !route.includes("/:"));

/**
 * Every page route the app really has, read from src/app at config load.
 *
 * headers() in next.config matches request paths, not responses, so a blanket rule
 * over "every extensionless path" also covers paths that do not exist: a 404 inherited
 * the public ten-minute cache and a shared cache could keep answering 404 for a route
 * we had just shipped. Enumerating the real pages, and giving the not-found catch-all
 * its own no-store rule, keeps the public cache to pages that exist.
 *
 * Route groups `(telugu)` and `(english)` contribute no segment; `[id]` becomes `:id`;
 * `[...missing]` is skipped here because it is the not-found surface, not a page.
 */
function pageRoutes(dir, base = "") {
  const routes = [];
  for (const entry of readdirSync(dir)) {
    const full = join(dir, entry);
    if (statSync(full).isDirectory()) {
      if (entry.startsWith("(") && entry.endsWith(")")) {
        routes.push(...pageRoutes(full, base));
        continue;
      }
      if (entry.startsWith("[...")) continue;
      const segment = entry.replace(/^\[(.+)\]$/, ":$1");
      routes.push(...pageRoutes(full, `${base}/${segment}`));
    } else if (entry === "page.tsx" || entry === "page.js" || entry === "page.jsx") {
      routes.push(base === "" ? "/" : base);
    }
  }
  return routes;
}


// A production build without BACKEND_URL bakes the fallback below
// (http://localhost:8000) into routes-manifest.json, so every /api, /docs,
// /openapi.json, /cards, /photos, /voice and /metrics proxy in the shipped
// artifact points at a backend that is not there. That failure is silent: the
// site builds, deploys, and then returns 500s on every API call. Fail the build
// loudly instead. `next dev` keeps the local default untouched.
//
// 2026-12-22: THIS GUARD ASKED THE WRONG QUESTION AND THE ANSWER WAS SATISFIED WITH THE WRONG
// VALUE. A build that set BACKEND_URL=http://127.0.0.1:8018 passed it and shipped a proxy target
// pointing at the CI runner's own backend port, so the live site answered 500 on /cards, /photos,
// /voice and /metrics. Two changes: the rewrites are now opt-in (MV_FRONT_PROXIES_API=1), so a
// Caddy-fronted artefact bakes no backend address at all and this requirement applies only when
// they ARE baked; and a loopback BACKEND_URL in a production build is refused outright below,
// because it is correct on the machine that built it and wrong on every host that runs it.
const backendUrl = (process.env.BACKEND_URL || "").trim();
if (process.env.NODE_ENV === "production" && process.env.MV_FRONT_PROXIES_API === "1" && !backendUrl) {
  throw new Error(
    [
      "",
      "BUILD STOPPED: BACKEND_URL is not set.",
      "",
      "A production build needs the backend origin because next.config rewrites",
      "/api, /docs, /openapi.json, /cards, /photos, /voice and /metrics to it at",
      "build time. Without it they would all point at http://localhost:8000.",
      "",
      "Set it and build again, for example:",
      "  BACKEND_URL=https://api.example.com npm run build",
      "",
      "Local development is unaffected: `next dev` still defaults to",
      "http://localhost:8000.",
      "",
    ].join("\n"),
  );
}

// A loopback backend in a production build is always wrong, whether or not the rewrites are
// enabled: rewrites are compiled in, and the standalone server reads BACKEND_URL at runtime from
// its own process environment, so a loopback value at build time can only be a value invented to
// satisfy a check. Refuse it. 2026-12-22: http://127.0.0.1:8018 reached a live artefact this way.
const MV_LOOPBACK_BACKEND = /^https?:\/\/(127\.\d+\.\d+\.\d+|localhost|0\.0\.0\.0|\[::1\])(:\d+)?(\/|$)/i;
// The refusal applies ONLY when the rewrites are actually baked. A build-time loopback backend is
// legitimate and necessary: pages are prerendered during `next build` and on a build runner the only
// backend address is a loopback one. What must never happen is a loopback address reaching the
// ARTEFACT'S ROUTING, and that is asserted on the OUTPUT after the build instead - see
// scripts/assert-no-loopback-rewrites.mjs, which runs as postbuild.
if (process.env.NODE_ENV === "production" && process.env.MV_FRONT_PROXIES_API === "1" && MV_LOOPBACK_BACKEND.test(backendUrl)) {
  throw new Error(
    [
      "",
      "BUILD STOPPED: BACKEND_URL is a loopback address.",
      "",
      "  BACKEND_URL=" + backendUrl,
      "",
      "Next bakes rewrite targets into the build, so this address would be correct on the machine",
      "that built it and wrong on every host that runs the artefact. It also cannot be what the",
      "server needs at runtime: the deployed process gets BACKEND_URL from its own environment",
      "(the pm2 eco), not from the build.",
      "",
      "For a Caddy-fronted build (the OCI deployment) leave BACKEND_URL unset: Caddy routes /api,",
      "/cards, /photos, /voice, /docs, /openapi.json and /metrics to the backend itself.",
      "For a build where the frontend is the only origin in front of the backend, set",
      "MV_FRONT_PROXIES_API=1 and give BACKEND_URL an address reachable from the deployed host.",
      "",
    ].join("\n"),
  );
}

/** @type {import('next').NextConfig} */
const nextConfig = {
  // Metadata for a route that awaits data (the vendor detail layout) was flushed after the
  // shell: on the raw response the head closed at 1,739 and the description appeared at
  // 85,472 for Chrome and Googlebot, so a crawler could read a page with no description in
  // its head. Blocking metadata for every user agent puts it in the head for all of them,
  // and keeps the per-vendor title and description that a static fallback would have lost.
  htmlLimitedBots: /.*/,
  // Emit a minimal standalone server for the OCI Free Tier runtime image;
  // build dependencies and the full source tree stay out of production.
  output: "standalone",

  // Two builds of the same commit must produce the same tree, because BUILD_ID is
  // embedded in output paths: static/<BUILD_ID>/_buildManifest.js differs between
  // any two builds that let Next choose the id, so a byte-for-byte comparison of two
  // artifacts from one commit can never pass. Deriving the id from the same release
  // identity the artifact already carries (RELEASE_ID, else the short commit sha)
  // makes the paths stable, and makes a release directory identifiable from the
  // filesystem without reading a manifest.
  //
  // A build with no commit identity gets no id rather than a random one: silently
  // falling back to a generated id is how the comparison came to be narrowed instead
  // of fixed.
  generateBuildId: async () => {
    if (releaseId) return releaseId;
    throw new Error(
      [
        "",
        "BUILD STOPPED: BUILD_ID cannot be derived from a commit.",
        "",
        "generateBuildId returns the release identity so two builds of the same",
        "commit produce the same paths. Neither RELEASE_ID nor a git commit is",
        "available here, so the id would be random and the artifact would stop",
        "being comparable to another build of the same commit.",
        "",
        "Set RELEASE_ID to the commit sha and build again, for example:",
        "  RELEASE_ID=$(git rev-parse --short=8 HEAD) npm run build",
        "",
      ].join("\n"),
    );
  },

  // Inlined into the server bundle at build time; /healthz reports this and nothing else.
  env: {NEXT_RELEASE_ID: releaseId},

  // Arena's browser preview is served from a sandboxed *.e2b.app origin; allow
  // that host family so Next.js dev assets and HMR work inside the preview.
  allowedDevOrigins: ["*.e2b.app"],

  // Type errors must fail production builds; silently shipping broken UI is unsafe.
  typescript: { ignoreBuildErrors: false },

  // /api/* ni backend ki proxy — browser localhost ni touch cheyyadu (CORS + docker friendly)
  // Docker: BACKEND_URL=http://backend:8000 · Local/sandbox: http://localhost:8000
  // The frontend proxies these paths to the backend ONLY in a deployment where the frontend is
  // the single origin in front of it (the Docker shape: BACKEND_URL=http://backend:8000). In the
  // OCI deployment Caddy routes all seven paths to the backend itself, so these rewrites cannot
  // fire there and the correct number of baked proxy targets in that artefact is zero. They are
  // opt-in for that reason: a rewrite that cannot fire is dead code that only shows itself as a
  // 500 on the day it can.
  async rewrites() {
    if (process.env.MV_FRONT_PROXIES_API !== "1") return [];
    const backend = backendUrl;
    if (!backend) {
      throw new Error("MV_FRONT_PROXIES_API=1 requires BACKEND_URL to be set; refusing to bake an empty proxy target");
    }
    return [
      { source: '/api/:path*', destination: `${backend}/api/:path*` },
      { source: '/docs', destination: `${backend}/docs` },
      { source: '/openapi.json', destination: `${backend}/openapi.json` },
      { source: '/cards/:path*', destination: `${backend}/cards/:path*` },
      { source: '/photos/:path*', destination: `${backend}/photos/:path*` },
      { source: '/voice/:path*', destination: `${backend}/voice/:path*` },
      // Metrics stay disabled unless the backend receives the operator token;
      // proxying the path lets an internal OCI/Prometheus scrape work through
      // the same private frontend boundary without publishing port 8000.
      { source: '/metrics', destination: `${backend}/metrics` },
    ];
  },

  // R14 FIX: /remarriage పాత client-side hack (component render + JS router.replace)
  // తీసేసి config-level 308 permanent redirect పెట్టాం — ఇది edge/server layer లోనే
  // నిజమైన HTTP redirect header పంపుతుంది (curl/crawlers/browsers అందరికీ ఒకేలా పనిచేస్తుంది).
  //
  // COMMUNITY SLUG RENAMES. A community whose public slug changed keeps its old address
  // answering a permanent redirect rather than a 404, in both locales and for every role
  // and district page under it: `:rest` carries the `-bride`, `-groom`, `-bride-hyderabad`
  // tail across unchanged, so one rule per locale covers the whole family. 301 rather than
  // the 308 `permanent: true` produces: this is an address move, 301 is what every crawler,
  // old link and bookmark already knows how to follow, and the verification for this change
  // asks for exactly that status. The list comes from lib/public-slugs.mjs, the same map
  // the pages are built from, so a redirect cannot disagree with the slug in the sitemap.
  async redirects() {
    const renames = renamedSlugs().flatMap(({from, to}) =>
      ["", "/en"].map((prefix) => ({
        source: `${prefix}/castes/${from}-:rest`,
        destination: `${prefix}/castes/${to}-:rest`,
        statusCode: 301,
      })),
    );
    return [
      { source: '/remarriage', destination: '/second-marriage', permanent: true },
      ...renames,
    ];
  },

  async headers() {
    // 🛡️ R11: production lo SAMEORIGIN (clickjacking block — matrimony site ki must).
    // Dev/preview lo ALLOWALL (sandbox iframe preview kavali).
    const isProd = process.env.NODE_ENV === 'production';
    // 🖼️ PREVIEW/EMBED OPT-IN (deploy round): a production build must still be
    // embeddable in *explicitly trusted* origins — staging/review iframes, the
    // Arena preview proxy, an internal QA frame. Default stays locked
    // (frame-ancestors 'self'), so nothing changes on manavivaha.in unless
    // EMBED_ALLOWED_ORIGINS is set in the environment. Space-separated list of
    // full origins, e.g. "https://qa.manavivaha.in https://*.e2b.app".
    const embedOrigins = (process.env.EMBED_ALLOWED_ORIGINS || '')
      .split(/[\s,]+/)
      .map((o) => o.trim())
      .filter(Boolean);
    const embeddable = !isProd || embedOrigins.length > 0;
    const frameAncestors = embeddable
      ? ["'self'", ...embedOrigins].join(' ')
      : "'self'";
    // 🛡️ P1 security fix: Content-Security-Policy was completely missing.
    // Allowlist built from an actual audit of this app's external resource
    // usage (not a generic template): Razorpay is the only third-party
    // script/frame this app loads (`PayBox.tsx` injects
    // checkout.razorpay.com at runtime for the payment widget); there is no
    // next/image remote-domain usage, no Google Fonts/Analytics/GTM, and the
    // three `dangerouslySetInnerHTML` sites are one fixed language bootstrap
    // plus two JSON-LD blocks. Dynamic JSON-LD uses the shared script-safe
    // serializer; it is data, not executable application code.
    // `'unsafe-inline'` is kept for script/style because this app has no
    // nonce-based CSP plumbing yet (Next.js's own hydration bootstrap +
    // several inline `<style>`/`<script type="application/ld+json">` blocks
    // need it) — a nonce-based upgrade is a larger, separately-justified
    // follow-up (see SECURITY_AUDIT.md), not bundled into this pass to avoid
    // risking a silent breakage across 40+ pages. Only applied in production
    // — left off in dev so Turbopack HMR (inline eval, websocket) and the
    // Arena sandbox iframe preview are unaffected.
    const csp = [
      "default-src 'self'",
      "script-src 'self' 'unsafe-inline' https://checkout.razorpay.com",
      "style-src 'self' 'unsafe-inline'",
      "img-src 'self' data: blob: https:",
      "font-src 'self' data:",
      "connect-src 'self' https://checkout.razorpay.com https://*.razorpay.com",
      "frame-src https://api.razorpay.com https://checkout.razorpay.com",
      "object-src 'none'",
      "base-uri 'self'",
      "form-action 'self'",
      `frame-ancestors ${frameAncestors}`,
    ].join('; ');
    // X-Frame-Options has no allowlist syntax: keep SAMEORIGIN for production
    // builds and let CSP frame-ancestors (which modern browsers honour first)
    // carry the explicit trusted origins when EMBED_ALLOWED_ORIGINS is set.
    const base = isProd
      ? [
          { key: 'Strict-Transport-Security', value: 'max-age=31536000; includeSubDomains; preload' },
          { key: 'X-Frame-Options', value: 'SAMEORIGIN' },
          { key: 'X-Content-Type-Options', value: 'nosniff' },
          { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
          { key: 'Permissions-Policy', value: 'camera=(self), microphone=(self), geolocation=()' },
          { key: 'Content-Security-Policy', value: csp },
        ]
      : [{ key: 'X-Frame-Options', value: 'ALLOWALL' }];
    return [
      { source: '/(.*)', headers: base },
      {
        // 📄 HTML documents: bound how long any shared cache may keep a prerendered page.
        // Next serves a fully prerendered route with `s-maxage=31536000` (one year), so a
        // copy of a superseded build - and any claim written into it - can keep reaching a
        // link preview, a crawler or a search result long after the fix is live. Ten minutes
        // of shared-cache freshness, with ten minutes of allowed stale-while-revalidate,
        // keeps the served copy honest without adding origin work on every request.
        source: '/',
        headers: [{ key: 'Cache-Control', value: 'public, max-age=0, s-maxage=600, stale-while-revalidate=600' }],
      },
      {
        // 🚫 app/(telugu)/[...missing] and its English twin render the not-found page for
        // any path that does not exist, and they were inheriting the public ten-minute
        // cache: a shared cache was allowed to keep answering 404 for a route we had just
        // shipped, which is the failure this deploy exists to end. `:missing+` needs at
        // least one segment, so the homepage keeps its public rule, and the per-page rules
        // below override this one for every path that does exist. Defence against a cache
        // remembering a route we just created, not against a stale 404 anyone has observed.
        source: '/:missing+',
        headers: [{ key: 'Cache-Control', value: 'private, no-store, max-age=0, must-revalidate' }],
      },
      {
        source: '/en/:missing+',
        headers: [{ key: 'Cache-Control', value: 'private, no-store, max-age=0, must-revalidate' }],
      },
      // Every page the app really has, one rule each. The list is read from src/app at
      // config load, so a new page gets its rule without anyone remembering this file.
      // These come after the not-found rule above so a real page keeps the public cache
      // even though the catch-all pattern would also match its path.
      ...cacheablePageRoutes.map((route) => ({
        source: route,
        headers: [{ key: 'Cache-Control', value: 'public, max-age=0, s-maxage=600, stale-while-revalidate=600' }],
      })),
      {
        // 🔒 Account routes are per-member pages. They used to fall through to the
        // extensionless-page rule, which marks every page `public, s-maxage=600`: a
        // shared cache may then keep one member's account HTML and serve it to the next
        // visitor for ten minutes, and a signed-in member gets the cached signed-out
        // shell first with the client gate flipping it after hydration. Neither is
        // acceptable for a page that is nobody's business but its owner's, so all four
        // account routes are private and uncacheable at the edge and in the browser.
        // One explicit source per route: an optional `(en/)?` group matched /en/me and
        // left /me on the public rule, which is exactly the kind of quiet half-fix this
        // is meant to end.
        source: '/me',
        headers: [{ key: 'Cache-Control', value: 'private, no-store, max-age=0, must-revalidate' }],
      },
      {
        source: '/requests',
        headers: [{ key: 'Cache-Control', value: 'private, no-store, max-age=0, must-revalidate' }],
      },
      {
        source: '/en/me',
        headers: [{ key: 'Cache-Control', value: 'private, no-store, max-age=0, must-revalidate' }],
      },
      {
        source: '/en/requests',
        headers: [{ key: 'Cache-Control', value: 'private, no-store, max-age=0, must-revalidate' }],
      },
      {
        source: '/:path*.:ext(png|jpg|jpeg|webp|avif|svg|ico|woff2|mp4)',
        headers: [{ key: 'Cache-Control', value: 'public, max-age=86400, stale-while-revalidate=604800' }],
      },
      { source: '/icons/fonts/manavivaha-telugu-v1.woff2', headers: [{ key: 'Cache-Control', value: 'public, max-age=31536000, immutable' }] },
      { source: '/icons/fonts/manavivaha-telugu-en-v1.woff2', headers: [{ key: 'Cache-Control', value: 'public, max-age=31536000, immutable' }] },
      { source: '/icons/fonts/manavivaha-emoji-v1.woff2', headers: [{ key: 'Cache-Control', value: 'public, max-age=31536000, immutable' }] },
    ];
  },
};

export default nextConfig;
