#!/usr/bin/env node
// The copy gate's subject set, generated from the app directory rather than typed.
//
// The gate exists to compare what a reader sees. Its subject set used to be ten routes written into
// mv-flip.sh, which is 8.8 percent of the app and does not include the pages the site actually
// changes. This walks src/app the same way next.config.mjs walks it for its cache rules - route
// groups contribute no segment, `[...missing]` is the not-found surface and is skipped - and prints
// the STATIC page routes, one per line, sorted.
//
// Dynamic patterns are NOT in this set and cannot be: /p/[slug], /vendors/[id], /castes/[slug] and
// the rest have no finite URL set to fetch before a flip. Naming them here would be a lie about
// coverage; the runbook says which ones they are.
//
// usage: node scripts/copy-route-set.mjs [--check]
//   --check  exit 1 if deploy/host/mv-copy-routes.txt does not match this output
import {readdirSync, statSync, readFileSync} from "node:fs";
import {join, dirname} from "node:path";
import {fileURLToPath} from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const appDir = join(here, "..", "src", "app");
const committed = join(here, "..", "..", "deploy", "host", "mv-copy-routes.txt");

function routes(dir, base = "") {
  const out = [];
  for (const entry of readdirSync(dir)) {
    const full = join(dir, entry);
    if (statSync(full).isDirectory()) {
      if (entry.startsWith("(") && entry.endsWith(")")) { out.push(...routes(full, base)); continue; }
      if (entry.startsWith("[")) continue;            // dynamic patterns are not fetchable in advance
      out.push(...routes(full, `${base}/${entry}`));
    } else if (entry === "page.tsx" || entry === "page.js" || entry === "page.jsx") {
      out.push(base === "" ? "/" : base);
    }
  }
  return out;
}

const list = [...new Set(routes(appDir))].sort();
const body = list.join("\n") + "\n";

if (process.argv.includes("--check")) {
  let have = "";
  try { have = readFileSync(committed, "utf8"); } catch { have = ""; }
  if (have !== body) {
    const haveSet = new Set(have.split("\n").filter(Boolean));
    const wantSet = new Set(list);
    const missing = list.filter((r) => !haveSet.has(r));
    const stale = [...haveSet].filter((r) => !wantSet.has(r));
    console.error(`copy route set is stale: ${missing.length} route(s) missing, ${stale.length} no longer in the app`);
    for (const r of missing) console.error(`  MISSING ${r}`);
    for (const r of stale) console.error(`  STALE   ${r}`);
    console.error("run: node scripts/copy-route-set.mjs > ../../deploy/host/mv-copy-routes.txt");
    process.exit(1);
  }
  console.log(`copy route set matches the app: ${list.length} static routes`);
} else {
  process.stdout.write(body);
}
