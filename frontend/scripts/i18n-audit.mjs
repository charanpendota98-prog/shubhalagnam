#!/usr/bin/env node
/**
 * Translation audit (report only, never edits the site, exits 0 unless the
 * script itself breaks).
 *
 *   node scripts/i18n-audit.mjs [--root src] [--out artifacts/i18n-audit/report.csv]
 *                               [--ratio 0.6] [--min-words 4] [--summary]
 *
 * Finds (te, en) copy pairs written in the four shapes the codebase uses:
 *   t("te","en") / tr("te","en")          te first
 *   te ? "te" : "en"                       te first
 *   lang === "te" ? "te" : "en"            te first (en first for === "en")
 *   { te: "..", en: ".." } / { en, te }    either order
 * and reports, one CSV row per finding:
 *   te_no_telugu      te slot has letters but no Telugu script
 *   te_equals_en      te slot identical to en slot
 *   telugu_in_en      Telugu script inside the English slot
 *   te_english_ratio  te slot is mostly English words (jargon sentence)
 *   aria_literal      aria-label / alt / title / placeholder literal, not localised
 *   jsx_literal       hardcoded English text between JSX tags
 *   metadata_i18n     route missing from metadata-i18n, or its te copy is not Telugu
 *
 * Everyday English words (login, account, profile, OTP, badge ...) are allowed
 * inside Telugu sentences, so they do not count toward the English ratio.
 */
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const TELUGU = /[\u0C00-\u0C7F]/;
const LATIN_WORD = /[A-Za-z][A-Za-z'-]*/g;

export { ALLOWED_ENGLISH } from "./i18n-allowed-english.mjs";
import { ALLOWED_ENGLISH } from "./i18n-allowed-english.mjs";

const S = String.raw`("(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'|\x60(?:[^\x60\\$]|\\.|\$(?!\{))*\x60)`;
const PAIR_SHAPES = [
  { name: "t()", re: new RegExp(String.raw`\b(?:t|tr)\(\s*${S}\s*,\s*${S}`, "g"), order: "te-en" },
  { name: "te?:", re: new RegExp(String.raw`\bte\s*\?\s*${S}\s*:\s*${S}`, "g"), order: "te-en" },
  { name: "lang=te?:", re: new RegExp(String.raw`\blang\s*===?\s*["']te["']\s*\?\s*${S}\s*:\s*${S}`, "g"), order: "te-en" },
  { name: "lang=en?:", re: new RegExp(String.raw`\blang\s*===?\s*["']en["']\s*\?\s*${S}\s*:\s*${S}`, "g"), order: "en-te" },
  { name: "{te,en}", re: new RegExp(String.raw`\bte\s*:\s*${S}\s*,\s*en\s*:\s*${S}`, "g"), order: "te-en" },
  { name: "{en,te}", re: new RegExp(String.raw`\ben\s*:\s*${S}\s*,\s*te\s*:\s*${S}`, "g"), order: "en-te" },
];

export function unquote(lit) {
  const body = lit.slice(1, -1);
  return body.replace(/\\(["'`\\])/g, "$1").replace(/\\n/g, " ").replace(/\s+/g, " ").trim();
}

/** Extract Telugu-side literals with source positions from the pair forms scanSource understands. */
export function extractTeluguSlots(text) {
  const slots = [];
  for (const shape of PAIR_SHAPES) {
    shape.re.lastIndex = 0;
    let m;
    while ((m = shape.re.exec(text))) {
      const a = unquote(m[1]);
      const b = unquote(m[2]);
      slots.push({ text: shape.order === "te-en" ? a : b, index: m.index, shape: shape.name });
    }
  }
  return slots;
}

export function englishRatio(text) {
  const words = (text.match(LATIN_WORD) || []).map((w) => w.toLowerCase());
  const teWords = text.split(/\s+/).filter((w) => TELUGU.test(w)).length;
  const english = words.filter((w) => !ALLOWED_ENGLISH.has(w) && w.length > 1);
  const total = english.length + teWords;
  return { english: english.length, total, ratio: total ? english.length / total : 0, sample: english.slice(0, 6) };
}

/** Machine strings that are not copy: locale codes, slugs, paths, short acronyms. */
export function isNonCopy(text) {
  const t = text.trim();
  if (!t) return true;
  if (/^[a-z]{2,3}[-_][A-Z]{2}$/.test(t)) return true; // te-IN, te_IN
  if (/^(te|en)$/.test(t)) return true; // bare locale selector
  if (/^[a-z][a-z0-9]*[_\-./:][a-z0-9_\-./:]*$/.test(t)) return true; // slug with a separator
  if (/^[a-z]+[0-9]+[a-z0-9]*$/.test(t)) return true; // id-like
  if (/^[/#.?]/.test(t)) return true; // path or fragment
  if (/^[A-Z0-9]{1,5}$/.test(t)) return true; // OC, BC, OTP
  if (!/[A-Za-z\u0C00-\u0C7F]/.test(t)) return true; // numbers and symbols only
  return false;
}

// The Telugu brand name is allowed in English copy, bare or in parentheses.
const BRAND_TELUGU = /\s*\(\s*మన వివాహ\s*\)|మన వివాహ\s*\(\s*Mana Vivaha\s*\)|మన వివాహ/g;

/** Findings for one (te, en) pair. */
export function checkPair(te, en, opts = { ratio: 0.6, minWords: 4 }) {
  const out = [];
  if (!te.trim() || !en.trim()) {
    // Not a pair (for example te ? "x" : ""), but Telugu in the English slot is still wrong.
    if (TELUGU.test(en.replace(BRAND_TELUGU, ""))) out.push(["telugu_in_en", "high", "Telugu script in the English slot"]);
    return out;
  }
  if (isNonCopy(te) && isNonCopy(en)) return out;
  const onlyAllowedWords = (text) => (text.match(LATIN_WORD) || []).every((w) => ALLOWED_ENGLISH.has(w.toLowerCase()) || w.length < 2);
  const hasLetters = /[A-Za-z\u0C00-\u0C7F]/.test(te);
  if (hasLetters && !TELUGU.test(te)) {
    const onlyAllowed = (te.match(LATIN_WORD) || []).every((w) => ALLOWED_ENGLISH.has(w.toLowerCase()) || w.length < 2);
    if (te === en) {
      if (!onlyAllowedWords(te)) out.push(["te_equals_en", te.split(/\s+/).length <= 2 ? "medium" : "high", "te slot is identical to en slot and has no Telugu"]);
    }
    else if (!onlyAllowed) out.push(["te_no_telugu", "high", "te slot has no Telugu script"]);
  } else if (te && te === en && !onlyAllowedWords(te)) {
    out.push(["te_equals_en", "medium", "te slot is identical to en slot"]);
  }
  if (TELUGU.test(en.replace(BRAND_TELUGU, ""))) out.push(["telugu_in_en", "high", "Telugu script in the English slot"]);
  if (TELUGU.test(te)) {
    const r = englishRatio(te);
    if (r.total >= opts.minWords && r.ratio > opts.ratio) {
      out.push(["te_english_ratio", "medium", `English ratio ${r.ratio.toFixed(2)} (${r.english}/${r.total}); e.g. ${r.sample.join(" ")}`]);
    }
  }
  return out;
}

function lineOf(text, index) {
  let line = 1;
  for (let i = 0; i < index; i++) if (text.charCodeAt(i) === 10) line++;
  return line;
}

export function scanSource(text, file, opts) {
  const rows = [];
  for (const shape of PAIR_SHAPES) {
    shape.re.lastIndex = 0;
    let m;
    while ((m = shape.re.exec(text))) {
      const a = unquote(m[1]);
      const b = unquote(m[2]);
      const [te, en] = shape.order === "te-en" ? [a, b] : [b, a];
      for (const [check, severity, detail] of checkPair(te, en, opts)) {
        rows.push({ check, severity, file, line: lineOf(text, m.index), te, en, detail: `${detail} [${shape.name}]` });
      }
    }
  }
  if (file.endsWith(".tsx")) {
    const attr = /\b(aria-label|aria-description|alt|title|placeholder)\s*=\s*"([^"{}]*)"/g;
    let m;
    while ((m = attr.exec(text))) {
      const value = m[2].trim();
      const words = (value.match(LATIN_WORD) || []).filter((w) => !ALLOWED_ENGLISH.has(w.toLowerCase()));
      if (words.length >= 1 && !TELUGU.test(value) && /[A-Za-z]{3,}/.test(value)) {
        rows.push({ check: "aria_literal", severity: m[1].startsWith("aria") ? "high" : "low", file, line: lineOf(text, m.index), te: "", en: value, detail: `${m[1]} is a fixed English string, not tied to the language switch` });
      }
    }
    const jsx = />\s*([A-Z][A-Za-z][^<>{}\n=;]{5,}?)\s*</g;
    while ((m = jsx.exec(text))) {
      const value = m[1].trim();
      const words = value.match(LATIN_WORD) || [];
      const notCode = !/[(){}[\]=;|&]|=>|\bimport\b|\bexport\b|\bconst\b|\breturn\b/.test(value);
      if (words.length >= 2 && !TELUGU.test(value) && notCode && words.some((w) => !ALLOWED_ENGLISH.has(w.toLowerCase()))) {
        rows.push({ check: "jsx_literal", severity: "low", file, line: lineOf(text, m.index), te: "", en: value, detail: "English text written directly in JSX" });
      }
    }
  }
  return rows;
}

export function auditMetadata(root) {
  const rows = [];
  const metaFile = path.join(root, "lib", "metadata-i18n.ts");
  const routesFile = path.join(root, "lib", "locale-routes.json");
  if (!fs.existsSync(metaFile) || !fs.existsSync(routesFile)) {
    console.warn(`i18n audit WARNING: metadata check skipped, ${!fs.existsSync(metaFile) ? metaFile : routesFile} not found`);
    return rows;
  }
  const text = fs.readFileSync(metaFile, "utf8");
  const routes = JSON.parse(fs.readFileSync(routesFile, "utf8"));
  const block = text.slice(text.indexOf("ROUTE_COPY"));
  const entry = /^\s{2}"([^"]+)":\s*\{\s*\n\s*te:\s*\{\s*title:\s*("[^"\n]*"),\s*description:\s*("[^"\n]*")[^}]*\},\s*\n\s*en:\s*\{\s*title:\s*("[^"\n]*"),\s*description:\s*("[^"\n]*")/gm;
  const seen = new Map();
  let m;
  while ((m = entry.exec(block))) seen.set(m[1], { teT: unquote(m[2]), teD: unquote(m[3]), enT: unquote(m[4]), enD: unquote(m[5]), index: text.indexOf(m[0]) });
  for (const route of routes) {
    if (route.includes("[")) continue; // dynamic routes build their own metadata
    if (!seen.has(route)) {
      rows.push({ check: "metadata_i18n", severity: "medium", file: "src/lib/metadata-i18n.ts", line: 0, te: "", en: route, detail: "route has no localized metadata entry" });
      continue;
    }
    const c = seen.get(route);
    const line = lineOf(text, c.index);
    for (const [slot, te, en] of [["title", c.teT, c.enT], ["description", c.teD, c.enD]]) {
      if (!TELUGU.test(te)) rows.push({ check: "metadata_i18n", severity: "high", file: "src/lib/metadata-i18n.ts", line, te, en, detail: `${route} te ${slot} has no Telugu` });
      else if (te === en) rows.push({ check: "metadata_i18n", severity: "high", file: "src/lib/metadata-i18n.ts", line, te, en, detail: `${route} te ${slot} equals en` });
    }
  }
  return rows;
}

function walk(dir, out = []) {
  for (const name of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, name.name);
    if (name.isDirectory()) walk(p, out);
    else if (/\.(tsx?|mjs|jsx?)$/.test(name.name)) out.push(p);
  }
  return out;
}

export function csvCell(v) {
  const s = String(v ?? "");
  return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

export function runAudit({ root, ratio = 0.6, minWords = 4 }) {
  const frontend = path.resolve(root, "..");
  const rows = [];
  let files = 0;
  for (const file of walk(root).sort()) {
    files++;
    const rel = path.relative(frontend, file).split(path.sep).join("/");
    rows.push(...scanSource(fs.readFileSync(file, "utf8"), rel, { ratio, minWords }));
  }
  rows.push(...auditMetadata(root));
  return { rows, files };
}

export function summarize(rows) {
  const byCheck = {};
  const byFile = {};
  for (const r of rows) {
    byCheck[r.check] = byCheck[r.check] || { high: 0, medium: 0, low: 0, total: 0 };
    byCheck[r.check][r.severity]++;
    byCheck[r.check].total++;
    byFile[r.file] = (byFile[r.file] || 0) + 1;
  }
  const topFiles = Object.entries(byFile).sort((a, b) => b[1] - a[1]).slice(0, 15);
  return { total: rows.length, byCheck, topFiles };
}

async function main() {
  const args = process.argv.slice(2);
  // --fail-on money: the enforced mode. The ratio check above reports; this one
  // fails the build on a new mixed-language phrase on a money surface.
  if (args.includes("--fail-on")) {
    const scope = args[args.indexOf("--fail-on") + 1];
    if (scope !== "money") {
      console.error(`i18n audit: unknown --fail-on scope "${scope ?? ""}"; the only enforced scope is money`);
      process.exit(2);
    }
    const money = await import(new URL("./i18n-money-copy.mjs", import.meta.url).href);
    const findings = money.scanMoneyCopy();
    const baselineFile = money.baselinePath();
    const baseline = fs.existsSync(baselineFile)
      ? JSON.parse(fs.readFileSync(baselineFile, "utf8"))
      : { findings: [] };
    const known = new Set(baseline.findings.map((f) => f.key));
    const seen = new Set(findings.map(money.findingKey));
    const added = findings.filter((f) => !known.has(money.findingKey(f)));
    const fixed = [...known].filter((k) => !seen.has(k));
    console.log(`i18n audit --fail-on money: ${findings.length} findings, ${known.size} baselined`);
    for (const f of added) console.log(`  NEW      ${f.file}:${f.line}  "${f.phrase}"`);
    for (const k of fixed) console.log(`  RESOLVED ${k} (delete it from scripts/fixtures/i18n-money-copy-baseline.json)`);
    if (added.length || fixed.length) process.exit(1);
    console.log("i18n audit --fail-on money: clean");
    return;
  }

  const get = (flag, dflt) => {
    const i = args.indexOf(flag);
    return i >= 0 && args[i + 1] ? args[i + 1] : dflt;
  };
  const here = path.dirname(fileURLToPath(import.meta.url));
  const root = path.resolve(get("--root", path.join(here, "..", "src")));
  const artifacts = path.resolve(here, "..", "artifacts");
  const out = path.resolve(get("--out", path.join(artifacts, "i18n-audit", "report.csv")));
  const inside = (dir) => out === dir || out.startsWith(dir + path.sep);
  // Inside the checkout, frontend/artifacts/ is the only writable place. This is
  // checked before the temp-dir allowance on purpose: when the checkout itself
  // lives under os.tmpdir(), that allowance would otherwise rescue a target
  // inside the repo and the guard would silently switch itself off.
  const checkout = path.resolve(here, "..", "..");
  if (inside(checkout) && !inside(artifacts)) {
    console.error(`i18n audit: refusing to write ${out}; inside the checkout only frontend/artifacts/ may be written`);
    process.exit(2);
  }
  if (!inside(artifacts) && !inside(path.resolve(os.tmpdir()))) {
    console.error(`i18n audit: refusing to write ${out}; the report goes under frontend/artifacts/ or the system temp dir only`);
    process.exit(2);
  }
  const { rows, files } = runAudit({ root, ratio: Number(get("--ratio", "0.6")), minWords: Number(get("--min-words", "4")) });
  fs.mkdirSync(path.dirname(out), { recursive: true });
  const header = ["check", "severity", "file", "line", "te", "en", "detail"];
  const order = { high: 0, medium: 1, low: 2 };
  rows.sort((a, b) => order[a.severity] - order[b.severity] || a.file.localeCompare(b.file) || a.line - b.line);
  fs.writeFileSync(out, [header.join(","), ...rows.map((r) => header.map((h) => csvCell(r[h])).join(","))].join("\n") + "\n");
  const s = summarize(rows);
  console.log(`i18n audit: ${files} files, ${s.total} findings -> ${path.relative(process.cwd(), out)}`);
  for (const [check, c] of Object.entries(s.byCheck)) console.log(`  ${check.padEnd(18)} total ${String(c.total).padStart(4)}  high ${c.high}  medium ${c.medium}  low ${c.low}`);
  console.log("  top files:");
  for (const [f, n] of s.topFiles) console.log(`    ${String(n).padStart(4)}  ${f}`);
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) await main();
