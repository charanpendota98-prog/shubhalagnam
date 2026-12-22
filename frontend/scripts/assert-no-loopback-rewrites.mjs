// Assert the BUILT ARTEFACT carries no loopback proxy target.
//
// Why here and not at the input: pages are prerendered during `next build`, and those prerender
// fetches need a backend address, which on a build runner is necessarily a loopback one. Refusing
// a loopback BACKEND_URL at the input fights a correct thing. The defect this replaces was a
// loopback address BAKED INTO THE ARTEFACT'S ROUTING, where it means something different: the
// built server proxies /api to 127.0.0.1:8018 on whatever host runs it, and on the live box
// nothing listens there, which is the 500 on /cards, /photos, /voice and /metrics on 2026-12-22.
//
// So the check reads the output. It catches the failure whatever BACKEND_URL was during the build,
// whatever flags were set, and whoever set them.
import { readFileSync, existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join, resolve } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const manifestPath = process.argv[2]
  ? resolve(process.argv[2])
  : join(here, "..", ".next", "routes-manifest.json");

const LOOPBACK = /^https?:\/\/(127\.\d+\.\d+\.\d+|localhost|0\.0\.0\.0|\[::1\])(:|\/|$)/i;

if (!existsSync(manifestPath)) {
  // A build that produced no manifest is not this check's business to fail; something else will.
  console.log(`loopback-rewrites: no routes manifest at ${manifestPath}, nothing to assert`);
  process.exit(0);
}

const manifest = JSON.parse(readFileSync(manifestPath, "utf8"));
const groups = ["beforeFiles", "afterFiles", "fallback"];
const offences = [];
for (const group of groups) {
  for (const rule of manifest.rewrites?.[group] ?? []) {
    const dest = String(rule.destination ?? "");
    if (LOOPBACK.test(dest)) offences.push(`${group}: ${rule.source} -> ${dest}`);
  }
}

if (offences.length) {
  console.error(
    [
      "",
      "BUILD STOPPED: the built artefact routes to a loopback backend.",
      "",
      ...offences.map((o) => "  " + o),
      "",
      "Next bakes rewrite destinations into the artefact, so this address is correct only on the",
      "machine that built it. On the deployed host it points at a port nothing listens on, and every",
      "proxied path answers 500.",
      "",
      "For the OCI deployment Caddy routes /api, /cards, /photos, /voice, /docs, /openapi.json and",
      "/metrics to the backend itself, so the correct number of baked proxy targets in that artefact",
      "is ZERO: build with MV_FRONT_PROXIES_API unset. A loopback BACKEND_URL at build time is fine",
      "and is what the prerender fetches use; it must simply never reach the manifest.",
      "",
    ].join("\n"),
  );
  process.exit(1);
}

const total = groups.reduce((n, g) => n + (manifest.rewrites?.[g]?.length ?? 0), 0);
console.log(
  `loopback-rewrites: OK - ${total} baked rewrite target(s) in ${manifestPath}, none of them loopback`,
);
