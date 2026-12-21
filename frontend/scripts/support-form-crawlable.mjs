#!/usr/bin/env node
/**
 * A public HTML form must not become an indexable page.
 *
 * /api/support-bot/ticket-form is meant to be a plain HTML form a member fills in. It sits
 * under /api/, which robots.txt disallows, so a compliant crawler does not fetch it and it
 * cannot be indexed with content. That protection is one line in robots.ts away from
 * disappearing, and nothing else would notice: the route would keep returning 200
 * text/html, it would carry no canonical and no robots meta of its own, and Google would
 * index it as a thin duplicate of /contact with none of /contact's content.
 *
 * So this reads served bytes, not source, and requires ONE of:
 *   - the route does not serve a page (404/410/405/501). Nothing to index today. The guard
 *     says so out loud, because the day it starts serving 200 is the change that matters;
 *   - the route serves a page AND a crawler is told not to index it, either by a robots.txt
 *     rule that disallows the path (longest match wins, as a crawler reads it) or by
 *     noindex in X-Robots-Tag or <meta name="robots">.
 * and always: the path is not in the sitemap. An entry there is the site asking for the form
 * to be indexed, which no directive in the response can undo.
 *
 * 404 is a pass. 200 with no robots cover is a failure. A 5xx, or a sitemap this cannot
 * read, is a failure too: the check exists to be able to say the form is not indexable, and
 * it must not say that from evidence it could not gather.
 *
 *   BASE_URL=http://127.0.0.1:3100 node scripts/support-form-crawlable.mjs
 *   node scripts/support-form-crawlable.mjs      # against production
 */

const BASE = (process.env.BASE_URL || "https://manavivaha.in").replace(/\/+$/, "");
const FORM = "/api/support-bot/ticket-form";
const CRAWLER = "Googlebot";

async function get(url, userAgent) {
  const response = await fetch(url, {
    redirect: "follow",
    headers: userAgent ? { "user-agent": userAgent } : {},
    signal: AbortSignal.timeout(15000),
  });
  return { status: response.status, headers: response.headers, text: await response.text() };
}

/* robots.txt read the way a crawler reads it: the agent's own group if it has one,
   otherwise the wildcard group; then the longest matching pattern decides, and an Allow
   of the same length beats a Disallow. */
function parseGroups(text) {
  const groups = [];
  let current = null;
  let lastWasAgent = false;
  for (const raw of text.split(/\r?\n/)) {
    const line = raw.replace(/#.*$/, "").trim();
    if (!line) continue;
    const at = line.indexOf(":");
    if (at < 0) continue;
    const name = line.slice(0, at).trim().toLowerCase();
    const value = line.slice(at + 1).trim();
    if (name === "user-agent") {
      if (!current || !lastWasAgent) {
        current = { agents: [], rules: [] };
        groups.push(current);
      }
      current.agents.push(value.toLowerCase());
      lastWasAgent = true;
      continue;
    }
    lastWasAgent = false;
    if (!current) continue;
    if ((name === "allow" || name === "disallow") && value) {
      current.rules.push({ allow: name === "allow", pattern: value });
    }
  }
  return groups;
}

function rulesFor(text, agent) {
  const groups = parseGroups(text);
  const own = groups.filter((group) => group.agents.includes(agent.toLowerCase()));
  const chosen = own.length ? own : groups.filter((group) => group.agents.includes("*"));
  return chosen.flatMap((group) => group.rules);
}

function patternMatches(pattern, path) {
  const anchored = pattern.endsWith("$");
  const body = anchored ? pattern.slice(0, -1) : pattern;
  const source = body
    .split("*")
    .map((part) => part.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"))
    .join(".*");
  return new RegExp(`^${source}${anchored ? "$" : ""}`).test(path);
}

function disallowed(rules, path) {
  let best = null;
  for (const rule of rules) {
    if (!patternMatches(rule.pattern, path)) continue;
    const length = rule.pattern.replace(/\$$/, "").length;
    if (!best || length > best.length || (length === best.length && rule.allow && !best.allow)) {
      best = { length, allow: rule.allow };
    }
  }
  return best ? !best.allow : false;
}

const failures = [];
const say = (ok, line) => console.log(`${ok ? "ok  " : "FAIL"} ${line}`);

/* 1. The sitemap. Absence cannot be proven from a sitemap that did not load. */
let sitemapPaths = null;
try {
  const sitemap = await get(`${BASE}/sitemap.xml`);
  if (sitemap.status !== 200) {
    failures.push(`could not read the sitemap (HTTP ${sitemap.status}) - cannot prove the form is absent from it`);
  } else {
    sitemapPaths = [...sitemap.text.matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => m[1].replace(/^https?:\/\/[^/]+/, ""));
  }
} catch (error) {
  failures.push(`could not read the sitemap (${error.message}) - cannot prove the form is absent from it`);
}
if (sitemapPaths) {
  const listed = sitemapPaths.filter((path) => path === FORM || path.startsWith(`${FORM}?`));
  const apiPaths = sitemapPaths.filter((path) => path.startsWith("/api/") && !listed.includes(path));
  if (listed.length) {
    failures.push(`${FORM} is listed in the sitemap - the site is asking for the form to be indexed`);
  } else {
    say(true, `sitemap: ${sitemapPaths.length} URLs, none of them the form`);
  }
  for (const path of apiPaths) failures.push(`${path} is listed in the sitemap - an API path is being advertised for crawling`);
}

/* 2. robots.txt, for this crawler. */
let rules = [];
try {
  const robots = await get(`${BASE}/robots.txt`);
  if (robots.status !== 200) failures.push(`could not read robots.txt (HTTP ${robots.status})`);
  else rules = rulesFor(robots.text, CRAWLER);
} catch (error) {
  failures.push(`could not read robots.txt (${error.message})`);
}
const covered = disallowed(rules, FORM);

/* 3. The route itself, fetched as the crawler would fetch it. */
let outcome = "unknown";
try {
  const route = await get(`${BASE}${FORM}`, CRAWLER);
  const headerNoindex = /noindex/i.test(route.headers.get("x-robots-tag") || "");
  const metaNoindex = /<meta[^>]+name=["']robots["'][^>]*content=["'][^"']*noindex/i.test(route.text);
  const isHtml = /text\/html/i.test(route.headers.get("content-type") || "");

  if (route.status === 200) {
    if (covered || headerNoindex || metaNoindex) {
      outcome = "covered";
      const by = covered ? "robots.txt disallows the path" : headerNoindex ? "X-Robots-Tag: noindex" : "meta robots noindex";
      say(true, `${FORM}: HTTP 200 ${isHtml ? "HTML" : "non-HTML"}, not indexable - ${by}`);
    } else {
      outcome = "indexable";
      failures.push(
        `${FORM}: HTTP 200 ${isHtml ? "HTML" : "non-HTML"} with no robots.txt disallow, no X-Robots-Tag noindex and no meta robots noindex - a crawler can index the support form as a page`,
      );
    }
  } else if ([404, 410, 405, 501].includes(route.status)) {
    outcome = "absent";
    say(true, `${FORM}: HTTP ${route.status} - no page to index`);
    if (!covered) {
      console.log(
        `note ${FORM}: not covered by robots.txt either. Harmless while it serves ${route.status}; the day it serves 200 with no noindex, this check fails.`,
      );
    }
  } else if ([401, 403].includes(route.status)) {
    outcome = "absent";
    say(true, `${FORM}: HTTP ${route.status} - not a page a crawler can read`);
  } else if (route.status >= 500) {
    outcome = "inconclusive";
    failures.push(`${FORM}: HTTP ${route.status} - cannot tell whether the form is indexable from a failing response`);
  } else {
    outcome = "inconclusive";
    failures.push(`${FORM}: unexpected HTTP ${route.status}`);
  }
} catch (error) {
  outcome = "inconclusive";
  failures.push(`could not fetch ${FORM} (${error.message})`);
}

console.log(
  `support form: route=${outcome} robots=${covered ? "disallows the path" : "does not disallow it"} sitemap=${sitemapPaths ? (sitemapPaths.includes(FORM) ? "LISTED" : "absent") : "unreadable"}`,
);

if (failures.length) {
  for (const line of failures) console.log(`FAIL ${line}`);
  console.log(`${failures.length} failure(s) - the support form is not proven unindexable`);
  process.exit(1);
}
console.log("the support form is not indexable as a page");
