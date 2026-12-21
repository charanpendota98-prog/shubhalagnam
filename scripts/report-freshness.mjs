/**
 * Is a report fresh, and does it claim to be?
 *
 * Three severities, because one would be wrong in two of the three cases:
 *
 *   PRESENCE  A report that quotes command output must carry the tree it was run on or the
 *             time it was run. Without one, nothing in it can be checked. FAIL.
 *   TREE      A report about a different tree than main gets a warning naming both. A PR is
 *             cut from a base that is old by design, so this is usually legitimate and always
 *             worth knowing. WARN, exit 0.
 *   CURRENCY  A report that asserts the present - "main is", "now on main", "live is",
 *             "deployed" - against a sha that is not current is a false claim rather than a
 *             stale one. FAIL.
 *
 * Usage:
 *   node scripts/report-freshness.mjs --report <path> [--main <sha>] [--json]
 *
 * Exit: 0 when nothing failed (a warning may still have been printed), 1 on a failure.
 * A line containing "report-freshness: ignore" is skipped, so a report can quote the claim
 * it is correcting without tripping on it.
 */

import fs from "node:fs";
import { execFileSync } from "node:child_process";

export const CURRENCY_PHRASES = [
  "main is",
  "main now",
  "now on main",
  "on main now",
  "is on main",
  "verified on main",
  "currently on main",
  "live is",
  "is live",
  "deployed",
  "in production now",
];

const IGNORE = /report-freshness:\s*ignore/i;

export function currentMain(repoDir = process.cwd()) {
  try {
    return execFileSync("git", ["-C", repoDir, "rev-parse", "origin/main"], { encoding: "utf8" }).trim();
  } catch {
    return null;
  }
}

export function stripIgnored(text) {
  return String(text)
    .split("\n")
    .filter((line) => !IGNORE.test(line))
    .join("\n");
}

export function findTree(text) {
  const labelled = text.match(/^[ \t]*(?:tree|sha|commit|head|release)[:\s]+`?([0-9a-f]{7,40})\b/im);
  if (labelled) return { sha: labelled[1], how: "labelled" };
  for (const token of text.match(/\b[0-9a-f]{7,40}\b/g) || []) {
    if (/[0-9]/.test(token) && /[a-f]/.test(token)) return { sha: token, how: "unlabelled" };
  }
  return null;
}

export function findTimestamp(text) {
  const found = text.match(/\b(20\d\d-\d\d-\d\d[T ]\d\d:\d\d(?::\d\d)?(?:Z|[+-]\d\d:?\d\d)?)\b/);
  return found ? found[1] : null;
}

export function quotesCommandOutput(text) {
  return /```[a-z]*\n/.test(text) || /^[ \t]*\$ /m.test(text) || /^[ \t]*> /m.test(text);
}

export function findCurrencyClaims(text) {
  return CURRENCY_PHRASES.filter((phrase) =>
    new RegExp(`\\b${phrase.replace(/ /g, "\\s+")}\\b`, "i").test(text),
  );
}

function sameTree(a, b) {
  return Boolean(a && b) && (a.startsWith(b) || b.startsWith(a));
}

export function checkReport(text, { main = null } = {}) {
  const body = stripIgnored(text);
  const tree = findTree(body);
  const timestamp = findTimestamp(body);
  const claims = findCurrencyClaims(body);
  const findings = [];

  if (quotesCommandOutput(body) && !tree && !timestamp) {
    findings.push({
      severity: "FAIL",
      code: "presence",
      message:
        "the report quotes command output but carries no tree sha and no run timestamp, so nothing in it can be checked",
    });
  }

  if (claims.length && !tree) {
    findings.push({
      severity: "FAIL",
      code: "currency-without-tree",
      message: `the report asserts the present (${claims.map((c) => `"${c}"`).join(", ")}) with no tree to check it against`,
    });
  }

  if (tree && main && !sameTree(tree.sha, main)) {
    if (claims.length) {
      findings.push({
        severity: "FAIL",
        code: "currency-stale",
        message: `the report says ${claims.map((c) => `"${c}"`).join(", ")} about ${tree.sha}, and main is now ${main}`,
      });
    } else {
      findings.push({
        severity: "WARN",
        code: "tree",
        message: `report is about ${tree.sha}; main is now ${main}`,
      });
    }
  }

  if (tree && !main) {
    findings.push({
      severity: "WARN",
      code: "no-main",
      message: `report is about ${tree.sha}; main could not be resolved, so freshness was not checked`,
    });
  }

  const ok = !findings.some((finding) => finding.severity === "FAIL");
  return { ok, findings, tree: tree?.sha ?? null, timestamp, claims, main };
}

function parseArgs(argv) {
  const args = { report: null, main: null, json: false };
  for (let i = 0; i < argv.length; i += 1) {
    if (argv[i] === "--report") args.report = argv[++i];
    else if (argv[i] === "--main") args.main = argv[++i];
    else if (argv[i] === "--json") args.json = true;
    else if (argv[i] === "--help" || argv[i] === "-h") args.help = true;
    else throw new Error(`unknown argument: ${argv[i]}`);
  }
  return args;
}

function mainCli() {
  const args = parseArgs(process.argv.slice(2));
  if (args.help || !args.report) {
    console.log("usage: node scripts/report-freshness.mjs --report <path> [--main <sha>] [--json]");
    process.exit(args.help ? 0 : 2);
  }
  const text = fs.readFileSync(args.report, "utf8");
  const main = args.main || currentMain();
  const verdict = checkReport(text, { main });
  if (args.json) {
    console.log(JSON.stringify(verdict, null, 2));
  } else {
    for (const finding of verdict.findings) console.log(`${finding.severity}: ${finding.message}`);
    if (verdict.findings.length === 0) console.log("OK: no finding");
  }
  process.exit(verdict.ok ? 0 : 1);
}

if (import.meta.url === `file://${process.argv[1]}`) mainCli();
