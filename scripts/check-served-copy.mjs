/**
 * Check served bytes for the two copy claims Cherry has ruled out.
 *
 * Cherry's 2026-12-10 voice note: show the plan price and what it gives, never a
 * per-request cost. And we hold no UIDAI or MeitY approval, so no page may claim
 * Aadhaar or PAN verification. Both were live on 17 December: the pricing cards
 * read "₹99కు 5 రిక్వెస్ట్‌లు" and the Terms promised "Aadhaar/PAN/photo
 * verification".
 *
 * This reads the response bytes, not the source, so it catches what a visitor is
 * actually served, including copy that arrives from the plans API rather than
 * from a page file. Run it after a deploy, and against a local build before one:
 *
 *   node scripts/check-served-copy.mjs https://manavivaha.in
 *   node scripts/check-served-copy.mjs http://127.0.0.1:3108
 *
 * Exit 1 with the offending text and where it was found.
 */
import process from "node:process";

const FORBIDDEN = [
  {
    name: "per-request price framing (Telugu)",
    // "₹99కు 5 రిక్వెస్ట్లు" — a price stated as the rate for a number of requests.
    pattern: /₹\s?\d+\s*కు\s*\d+/u,
    why: "states a price as the rate for N requests; Cherry's 2026-12-10 instruction forbids it",
  },
  {
    name: "per-request price framing (English)",
    // "₹99 → 5 interest requests", "₹99 · 5 interest requests", "₹99 -> 8 requests"
    pattern: /₹\s?\d+\s*(?:→|->|·)\s*\d+\s*(?:interest\s+)?requests?/iu,
    why: "states a price as the rate for N requests; Cherry's 2026-12-10 instruction forbids it",
  },
  {
    name: "per-request cost field in the payload",
    pattern: /"per_profile"\s*:/u,
    why: "a per-request unit price in the public plans payload can be printed by any future page",
  },
  {
    name: "Aadhaar/PAN verification claim",
    // The claim, not the safety warnings that tell members never to share these.
    pattern: /(?:Aadhaar|ఆధార్)[^<]{0,40}(?:verification|వెరిఫ)/u,
    why: "we hold no UIDAI or MeitY approval and cannot run Aadhaar or PAN verification",
  },
];

const DEFAULT_PATHS = ["/pricing", "/en/pricing", "/requests", "/en/requests", "/terms", "/en/terms", "/bureau", "/en/bureau"];

const base = (process.argv[2] || "").replace(/\/+$/, "");
if (!base) {
  console.error("usage: node scripts/check-served-copy.mjs <base-url> [path ...]");
  process.exit(2);
}
const paths = process.argv.slice(3).length ? process.argv.slice(3) : DEFAULT_PATHS;

let failures = 0;
for (const path of paths) {
  const url = base + path;
  let text;
  try {
    const response = await fetch(url, { headers: { "user-agent": "manavivaha-copy-check" }, redirect: "follow" });
    text = await response.text();
    if (!response.ok) {
      // A page that will not load is not a page that passed.
      console.log(`  UNVERIFIED ${path} (HTTP ${response.status})`);
      failures += 1;
      continue;
    }
  } catch (error) {
    console.log(`  UNVERIFIED ${path} (${error.message})`);
    failures += 1;
    continue;
  }
  const hits = [];
  for (const rule of FORBIDDEN) {
    const match = text.match(rule.pattern);
    if (match) hits.push({ rule, match });
  }
  if (hits.length === 0) {
    console.log(`  ok ${path}`);
    continue;
  }
  failures += hits.length;
  for (const { rule, match } of hits) {
    const at = Math.max(0, match.index - 60);
    const around = text.slice(at, match.index + match[0].length + 60).replace(/\s+/g, " ");
    console.log(`  FAIL ${path} — ${rule.name}: ${rule.why}`);
    console.log(`       found ${JSON.stringify(match[0])} in: ${around}`);
  }
}

console.log(`check-served-copy: ${failures === 0 ? "PASS" : "FAIL"} (${paths.length} pages against ${base})`);
process.exit(failures === 0 ? 0 : 1);
