#!/usr/bin/env node
/**
 * Checks explicitly declared Telugu term decisions against every localized Te
 * slot, including values written entirely in English. It never infers a preferred
 * form; the decision table owns that choice, and counts are dated evidence.
 *
 *   node scripts/i18n-term-consistency.mjs [--root src] [--table ../docs/telugu-term-decisions.json]
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const TELUGU_CHAR = /[\u0C00-\u0C7F]/;
const TOKEN = /[A-Za-z]+(?:['’][A-Za-z]+)?|[\u0C00-\u0C7F\u200C\u200D]+/g;
const STRING_LITERAL = String.raw`("(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'|\x60(?:[^\x60\\]|\\.)*\x60)`;
const LOCALIZED_SHAPES = [
  { re: new RegExp(String.raw`\b(?:t|tr)\(\s*${STRING_LITERAL}\s*,\s*${STRING_LITERAL}`, "g"), teIndex: 1 },
  { re: new RegExp(String.raw`\bte\s*\?\s*${STRING_LITERAL}\s*:\s*${STRING_LITERAL}`, "g"), teIndex: 1 },
  { re: new RegExp(String.raw`\blang\s*===?\s*["']te["']\s*\?\s*${STRING_LITERAL}\s*:\s*${STRING_LITERAL}`, "g"), teIndex: 1 },
  { re: new RegExp(String.raw`\blang\s*===?\s*["']en["']\s*\?\s*${STRING_LITERAL}\s*:\s*${STRING_LITERAL}`, "g"), teIndex: 2 },
  { re: new RegExp(String.raw`\bte\s*:\s*${STRING_LITERAL}\s*,\s*en\s*:\s*${STRING_LITERAL}`, "g"), teIndex: 1 },
  { re: new RegExp(String.raw`\ben\s*:\s*${STRING_LITERAL}\s*,\s*te\s*:\s*${STRING_LITERAL}`, "g"), teIndex: 2 },
];

function unquote(literal) {
  let body = literal.slice(1, -1)
    .replace(/\\(["'`\\])/g, "$1")
    .replace(/\\n/g, " ")
    .replace(/\\t/g, " ");
  if (literal.startsWith("`")) body = body.replace(/\$\{(?:[^{}]|\{[^{}]*\})*\}/g, " ");
  return body.replace(/\s+/g, " ").trim();
}

function lineOf(text, index) {
  let line = 1;
  for (let i = 0; i < index; i += 1) if (text.charCodeAt(i) === 10) line += 1;
  return line;
}

function walk(dir, out = []) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      if (["node_modules", ".next", "__tests__", "__fixtures__"].includes(entry.name)) continue;
      walk(full, out);
    } else if (/\.(tsx?|jsx?|mjs)$/.test(entry.name)) out.push(full);
  }
  return out;
}

/** Extract every declared Te-side value, including English-only slots and metadata. */
export function extractLocalizedStrings(text, file) {
  const rows = [];
  for (const shape of LOCALIZED_SHAPES) {
    shape.re.lastIndex = 0;
    let match;
    while ((match = shape.re.exec(text))) {
      const value = unquote(match[shape.teIndex]);
      if (value.trim()) rows.push({ file, line: lineOf(text, match.index), text: value });
    }
  }
  const metadata = /\bte\s*:\s*\{([^{}]*)\}/g;
  let meta;
  while ((meta = metadata.exec(text))) {
    const literal = new RegExp(String.raw`\b(?:title|description)\s*:\s*${STRING_LITERAL}`, "g");
    let item;
    while ((item = literal.exec(meta[1]))) {
      const value = unquote(item[1]);
      if (value.trim()) {
        const offset = meta.index + meta[0].indexOf(meta[1]) + item.index;
        rows.push({ file, line: lineOf(text, offset), text: value });
      }
    }
  }
  rows.sort((a, b) => a.line - b.line);
  return rows;
}

export function collectStrings(root) {
  return walk(root).sort().flatMap((file) => extractLocalizedStrings(
    fs.readFileSync(file, "utf8"),
    path.relative(path.resolve(root, ".."), file).split(path.sep).join("/"),
  ));
}

export function normalizeForm(form) {
  return TELUGU_CHAR.test(form) ? form.normalize("NFC") : form.toLowerCase().replace(/[’']/g, "");
}

function validateTable(table) {
  if (!Array.isArray(table.terms)) throw new Error("Term decision table needs terms[]");
  const names = new Set();
  for (const entry of table.terms) {
    if (!entry.term || names.has(entry.term)) throw new Error("Every term needs a unique name");
    names.add(entry.term);
    if (!Array.isArray(entry.forms) || entry.forms.length < 2) throw new Error(`${entry.term} needs at least two known forms[]`);
    if (!entry.counted_at || !Array.isArray(entry.counts_at_snapshot)) throw new Error(`${entry.term} needs dated counts_at_snapshot[]`);
    if (!Array.isArray(entry.evidence_scopes)) throw new Error(`${entry.term} needs evidence_scopes[]`);
    const forms = new Set(entry.forms.map((form) => normalizeForm(String(form))));
    if (forms.size !== entry.forms.length) throw new Error(`${entry.term} has duplicate forms[]`);
    if (entry.canonical_form != null && !forms.has(normalizeForm(String(entry.canonical_form)))) {
      throw new Error(`${entry.term} canonical_form must be one of forms[]`);
    }
    if (entry.canonical_form != null && (!entry.decision?.decided_by || !entry.decision?.decided_at)) {
      throw new Error(`${entry.term} needs decision.decided_by and decision.decided_at when canonical_form is set`);
    }
    const snapshotForms = new Set(entry.counts_at_snapshot.map((item) => normalizeForm(String(item.form))));
    if (forms.size !== snapshotForms.size || [...forms].some((form) => !snapshotForms.has(form))) {
      throw new Error(`${entry.term} counts_at_snapshot must include every known form exactly once`);
    }
    for (const scope of entry.evidence_scopes) {
      if (!scope.label || !scope.file || !Array.isArray(scope.counts_at_snapshot)) throw new Error(`${entry.term} evidence scope needs label, file, and counts_at_snapshot[]`);
      const scopedForms = new Set(scope.counts_at_snapshot.map((item) => normalizeForm(String(item.form))));
      if (forms.size !== scopedForms.size || [...forms].some((form) => !scopedForms.has(form))) throw new Error(`${entry.term} scope ${scope.label} needs counts for every known form`);
    }
    if (entry.counts_at_snapshot.some((item) => !Number.isInteger(item.count) || item.count < 0)
      || entry.evidence_scopes.some((scope) => scope.counts_at_snapshot.some((item) => !Number.isInteger(item.count) || item.count < 0))) {
      throw new Error(`${entry.term} snapshot counts need non-negative integers`);
    }
  }
  return table;
}

/** Counts only the forms listed by a person in the decision table. */
export function checkDeclaredTerms(strings, table) {
  validateTable(table);
  const findings = [];
  const summaries = [];
  for (const entry of table.terms) {
    const knownForms = new Map(entry.forms.map((form) => [normalizeForm(String(form)), String(form)]));
    const counts = new Map([...knownForms.keys()].map((form) => [form, 0]));
    const occurrences = [];
    for (const row of strings) {
      TOKEN.lastIndex = 0;
      const seenInString = new Set();
      let match;
      while ((match = TOKEN.exec(row.text))) {
        const form = normalizeForm(match[0]);
        if (match.index > 0 && row.text[match.index - 1] === "/") continue; // route path segment, not copy
        if (!knownForms.has(form)) continue;
        counts.set(form, counts.get(form) + 1);
        if (!seenInString.has(form)) occurrences.push({ row, form });
        seenInString.add(form);
      }
    }
    const scopedCounts = entry.evidence_scopes.map((scope) => {
      const scoped = new Map([...knownForms.keys()].map((form) => [form, 0]));
      for (const row of strings) {
        if (row.file !== scope.file) continue;
        TOKEN.lastIndex = 0;
        let match;
        while ((match = TOKEN.exec(row.text))) {
          const form = normalizeForm(match[0]);
          if (match.index > 0 && row.text[match.index - 1] === "/") continue; // route path segment, not copy
          if (scoped.has(form)) scoped.set(form, scoped.get(form) + 1);
        }
      }
      return { label: scope.label, file: scope.file, counts: [...scoped.entries()].map(([form, count]) => ({ form, count })), snapshot: scope.counts_at_snapshot, beforeFix: scope.counts_all_te_slots_before_fix ?? null };
    });
    const currentCounts = [...counts.entries()].map(([form, count]) => ({ form, count }));
    summaries.push({ term: entry.term, canonicalForm: entry.canonical_form ?? null, counts: currentCounts, totalOccurrences: currentCounts.reduce((sum, item) => sum + item.count, 0), scopedCounts, entry });
    if (entry.canonical_form == null) continue;
    const canonical = normalizeForm(String(entry.canonical_form));
    for (const occurrence of occurrences) {
      if (occurrence.form === canonical) continue;
      findings.push({
        term: entry.term,
        file: occurrence.row.file,
        line: occurrence.row.line,
        string: occurrence.row.text,
        minorityForm: occurrence.form,
        minorityCount: counts.get(occurrence.form),
        canonicalForm: canonical,
        canonicalCount: counts.get(canonical),
        countedAt: entry.counted_at,
      });
    }
  }
  findings.sort((a, b) => a.file.localeCompare(b.file) || a.line - b.line || a.term.localeCompare(b.term));
  return { findings, summaries, stringCount: strings.length };
}

function parseArgs(args) {
  const get = (flag, fallback) => {
    const index = args.indexOf(flag);
    return index >= 0 && args[index + 1] ? args[index + 1] : fallback;
  };
  const here = path.dirname(fileURLToPath(import.meta.url));
  return {
    root: path.resolve(get("--root", path.join(here, "..", "src"))),
    table: path.resolve(get("--table", path.join(here, "..", "..", "docs", "telugu-term-decisions.json"))),
  };
}

async function main() {
  const options = parseArgs(process.argv.slice(2));
  const table = validateTable(JSON.parse(fs.readFileSync(options.table, "utf8")));
  const report = checkDeclaredTerms(collectStrings(options.root), table);
  console.log(`i18n term consistency: scanned ${report.stringCount} localized Te slots; ${report.findings.length} strings disagree with declared terms`);
  for (const summary of report.summaries) {
    const current = summary.counts.map(({ form, count }) => `${form}=${count}`).join(", ");
    const snapshot = summary.entry.counts_at_snapshot.map(({ form, count }) => `${form}=${count}`).join(", ");
    const state = summary.canonicalForm
      ? `canonical ${summary.canonicalForm}, decided by ${summary.entry.decision.decided_by} on ${summary.entry.decision.decided_at}`
      : "canonical form undecided";
    console.log(`TERM ${summary.term}: ${state}; current counts ${current} (${summary.totalOccurrences} occurrences); snapshot ${snapshot} (${summary.entry.counted_at})`);
    if (summary.entry.counts_all_te_slots_before_fix) {
      const beforeFix = summary.entry.counts_all_te_slots_before_fix.map(({ form, count }) => `${form}=${count}`).join(", ");
      console.log(`  widened all-Te-slot count before fixes: ${beforeFix} (${summary.entry.all_te_slots_before_fix_at})`);
    }
    if (summary.entry.decision?.basis) console.log(`  basis: ${summary.entry.decision.basis}`);
    for (const scope of summary.scopedCounts) {
      const currentScope = scope.counts.map(({ form, count }) => `${form}=${count}`).join(", ");
      const snapshotScope = scope.snapshot.map(({ form, count }) => `${form}=${count}`).join(", ");
      const beforeFixScope = scope.beforeFix?.map(({ form, count }) => `${form}=${count}`).join(", ");
      console.log(`  ${scope.label}: current ${currentScope}; snapshot ${snapshotScope}${beforeFixScope ? `; widened pre-fix ${beforeFixScope}` : ""}`);
    }
  }
  for (const row of report.findings) {
    console.log(`${row.file}:${row.line}: "${row.string}" uses ${row.minorityForm}; canonical ${row.canonicalForm} (${row.canonicalCount}), alternate ${row.minorityForm} (${row.minorityCount}), evidence ${row.countedAt}`);
  }
  process.exitCode = report.findings.length > 0 ? 1 : 0;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) await main();
