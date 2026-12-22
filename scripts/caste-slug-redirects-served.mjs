#!/usr/bin/env node
/**
 * A renamed community address must keep redirecting, on the live site, forever.
 *
 * lib/public-slugs.mjs moves a community's public slug in one place: the pages are built
 * at the new address, the sitemap lists it, the canonical and hreflang declare it, and
 * next.config.mjs answers a 301 from the old one. Everything except that last part lives
 * in the build, so the build's own tests prove it. The redirect lives in the running site -
 * Next's config, and whatever proxy sits in front of it - and nothing in a merge gate
 * reads it. If a route capture, a Caddy rule or a config tidy-up drops the redirect list,
 * a hundred live addresses become 404s and the repository stays green.
 *
 * So this asks the deployed site, over HTTP, as Googlebot:
 *   - every old address answers 301 (or 308) with a Location whose path is the new one;
 *   - every new address answers 200 and its canonical claims that same path;
 *   - the sitemap lists the new slug and does not list the old one.
 * It is read-only: GET requests to public pages, no login, no write.
 *
 *   node scripts/caste-slug-redirects-served.mjs                       # production
 *   BASE_URL=http://127.0.0.1:3200 node scripts/caste-slug-redirects-served.mjs
 *   SLUG_MAP_PATH=/tmp/fake-public-slugs.mjs node ...                  # the test's own map
 *
 * It runs in nightly-live.yml, after the rename is deployed: a check for a redirect that
 * is not deployed yet would be red every night for the right reason and the wrong one.
 */

import { pathToFileURL } from "node:url";
import path from "node:path";
import { fileURLToPath } from "node:url";

const BASE = (process.env.BASE_URL || process.argv[2] || "https://manavivaha.in").replace(/\/+$/, "");
const MAP_PATH = process.env.SLUG_MAP_PATH || path.join(path.dirname(fileURLToPath(import.meta.url)), "..", "frontend", "src", "lib", "public-slugs.mjs");
const PREFIXES = ["", "/en"];
/* The redirect rule carries the tail across with :rest, so the hubs and a district variant
   are what prove the rule. District slugs are taken from the sitemap rather than rebuilt
   here: the question is whether the addresses the site actually publishes move. */
const DISTRICT_SAMPLES = 2;

const failures = [];
const say = (ok, line) => {
  console.log(`${ok ? "ok  " : "FAIL"} ${line}`);
  if (!ok) failures.push(line);
};

let renames = [];
try {
  const map = await import(pathToFileURL(MAP_PATH).href);
  renames = map.renamedSlugs();
} catch (error) {
  console.log(`FAIL cannot read the slug map at ${MAP_PATH}: ${error.message}`);
  console.log("1 failure(s): the rename map is missing, so nothing here was checked");
  process.exit(1);
}
if (!renames.length) {
  console.log(`FAIL the slug map at ${MAP_PATH} lists no renames, so this check would pass by checking nothing`);
  process.exit(1);
}

async function head(url) {
  const response = await fetch(url, { redirect: "manual", headers: { "user-agent": "Googlebot" } });
  const body = response.status === 200 ? await response.text() : "";
  return { status: response.status, location: response.headers.get("location") || "", body };
}

const pathOf = (value) => {
  try { return new URL(value, BASE).pathname; } catch { return ""; }
};

let sitemapPaths = null;
try {
  const sitemap = await head(`${BASE}/sitemap.xml`);
  if (sitemap.status !== 200) failures.push(`could not read the sitemap (HTTP ${sitemap.status}) - cannot say which address the site publishes`);
  else sitemapPaths = new Set([...sitemap.body.matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => pathOf(m[1])));
} catch (error) {
  failures.push(`could not read the sitemap (${error.message})`);
}

for (const { from, to } of renames) {
  for (const prefix of PREFIXES) {
    const tails = [`-bride`, `-groom`];
    if (sitemapPaths) {
      const districts = [...sitemapPaths]
        .filter((p) => p.startsWith(`${prefix}/castes/${from}-`) && /-(bride|groom)-./.test(p))
        .slice(0, DISTRICT_SAMPLES);
      for (const districtPath of districts) tails.push(districtPath.slice(`${prefix}/castes/${from}`.length));
    }

    for (const tail of tails) {
      const oldPath = `${prefix}/castes/${from}${tail}`;
      const newPath = `${prefix}/castes/${to}${tail}`;
      const old = await head(`${BASE}${oldPath}`);
      const target = old.location ? pathOf(old.location) : "";
      const redirected = (old.status === 301 || old.status === 308) && target === newPath;
      say(redirected, `${oldPath} answers ${old.status}${old.location ? ` -> ${old.location}` : ""}${redirected ? "" : ` (expected a permanent redirect to ${newPath})`}`);

      const fresh = await head(`${BASE}${newPath}`);
      say(fresh.status === 200, `${newPath} answers ${fresh.status}${fresh.status === 200 ? "" : " (expected 200)"}`);
      if (fresh.status === 200) {
        const canonical = (fresh.body.match(/<link[^>]+rel="canonical"[^>]+href="([^"]+)"/i) || [])[1] || "";
        const canonicalPath = canonical ? pathOf(canonical) : "";
        say(canonicalPath === newPath, `${newPath} canonical is ${canonical || "(none)"}${canonicalPath === newPath ? "" : ` (expected a canonical at ${newPath})`}`);
        const robots = (fresh.body.match(/<meta[^>]+name="robots"[^>]+content="([^"]*)"/i) || [])[1] || "";
        if (/noindex/.test(robots)) console.log(`note ${newPath} carries "${robots}" - that is the community gate, not this move`);
      }
    }
  }

  if (sitemapPaths) {
    say(!sitemapPaths.has(`/castes/${from}-bride`), `the sitemap does not list /castes/${from}-bride`);
    say(sitemapPaths.has(`/castes/${to}-bride`), `the sitemap lists /castes/${to}-bride`);
  }
}

console.log(`\n${failures.length ? `${failures.length} failure(s): a renamed address is not redirecting as published` : "every renamed address redirects permanently, and every new address claims itself"}`);
process.exit(failures.length ? 1 : 0);
