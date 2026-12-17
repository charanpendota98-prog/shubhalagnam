#!/usr/bin/env node
/**
 * Money-surface mixed-language check — rule `te_english_run`.
 *
 * WHY THE EXISTING AUDIT CANNOT SEE THIS
 * scripts/i18n-audit.mjs fires `te_english_ratio` only above a 60% English
 * ratio and at least four words. A long Telugu sentence carrying six English
 * words scores about 0.2 and passes. A threshold that measures density cannot
 * see the defect, because the defect is a phrase, not a proportion. Six English
 * words in a Telugu sentence that sells a credit is a sentence a member reads
 * twice and trusts less.
 *
 * THE RULE
 * Inside any copy string that contains Telugu script, a run of two or more
 * consecutive Latin words is a finding when at least one of those words is not
 * in ALLOWED_ENGLISH (the same list the ratio check uses). One English word
 * ("Share", "WhatsApp", "credit") is how Telugu speakers actually talk and
 * passes. A phrase ("Sub-caste or sub-community", "share-ready promotion kit")
 * is copy someone did not finish writing in Telugu.
 *
 * SCOPE
 * MONEY_FILES only: the surfaces that carry a price, a credit, a refund or a
 * registration promise. The rest of the site is reported by i18n-audit.mjs and
 * swept by the vocabulary passes; this rule is the part that must be enforced
 * rather than remembered.
 *
 * BASELINE
 * scripts/fixtures/i18n-money-copy-baseline.json, same contract as
 * scripts/fixtures/i18n-assertion-baseline.json: a finding that is not in the
 * file fails, and an entry in the file that no longer occurs also fails, so the
 * list can only shrink. Regenerate deliberately, never casually:
 *   node scripts/i18n-money-copy.test.mjs --update
 *
 * ONE THING THAT WILL BITE WHOEVER MOVES ALLOWED_ENGLISH
 * It lives in scripts/i18n-allowed-english.mjs, not in i18n-audit.mjs, and it
 * must stay there. The first version of this patch imported it from
 * i18n-audit.mjs while i18n-audit.mjs loaded this module: a cycle, and because
 * i18n-audit ends with a top-level `await main()`, the cycle deadlocked that
 * await and the process exited 0 having printed nothing. A gate that exits 0
 * because it never ran is the exact failure mode this rule exists to catch, so
 * the constant is a separate module and both checks import it from there.
 *
 * THE THIRD SHAPE OF THE SAME DEFECT, WHICH THIS RULE CANNOT SEE
 * A whole string that never entered the Telugu path at all. The vendors hero
 * and the vendor-register lead rendered their category list in English inside
 * both languages, outside any te check, so a Telugu page carried sixteen
 * English nouns in a row. No phrase rule can find that, because there is no
 * Telugu string to look inside; the fix was to make the list conditional. When
 * a page looks clean and still reads half English, look for the string that was
 * never asked what language it is.
 *
 * WHAT THIS DOES NOT COVER (named so the guard is not trusted for more than it
 * does): copy that is entirely English inside a Telugu page, JSX text rendered
 * from a data file, and a mixed phrase that happens to use only allowlisted
 * words. Those stay with the vocabulary passes.
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { ALLOWED_ENGLISH } from "./i18n-allowed-english.mjs";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const TELUGU = /[\u0C00-\u0C7F]/;

/** Surfaces that carry a price, a credit, a refund or a registration promise. */
export const MONEY_FILES = [
  "src/app/(telugu)/pricing/page-client.tsx",
  "src/app/(telugu)/register/page-client.tsx",
  "src/app/(telugu)/refund/page-client.tsx",
  "src/app/(telugu)/vendors/page-client.tsx",
  "src/app/(telugu)/vendors/register/vendor-register-client.tsx",
];

/** Attribute values that are machine tokens, not copy. */
const NON_COPY_ATTRS =
  /\b(?:className|class|style|href|src|id|key|fill|stroke|viewBox|d|width|height|role|type|name|value|preset|variant|size|max|min|step|aria-hidden|aria-describedby|data-[\w-]+|dangerouslySetInnerHTML)="[^"]*"/g;

const LITERAL = /"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'|`(?:[^`\\]|\\.)*`/g;
const JSX_TEXT = />([^<>{}]+)</g;

const wordsOf = (text) => {
  const out = [];
  const re = /[A-Za-z][A-Za-z'\u2019]*/g;
  let m;
  while ((m = re.exec(text))) out.push({ word: m[0], start: m.index, end: m.index + m[0].length });
  return out;
};

const GAP = /^[\s\-\u2013\/]*$/;

/**
 * Runs of two or more consecutive Latin words inside `text`, keeping the run
 * when at least one word is outside ALLOWED_ENGLISH.
 */
export function mixedRuns(text) {
  const words = wordsOf(text);
  const runs = [];
  let current = [];
  for (let i = 0; i < words.length; i += 1) {
    const prev = words[i - 1];
    const gap = prev ? text.slice(prev.end, words[i].start) : null;
    const joined = prev && GAP.test(gap) && /\s|\-|\u2013|\//.test(gap);
    if (!prev || !joined) {
      if (current.length >= 2) runs.push(current);
      current = [words[i]];
    } else {
      current.push(words[i]);
    }
  }
  if (current.length >= 2) runs.push(current);
  const found = [];
  for (const run of runs) {
    const phrase = run.map((w) => w.word).join(" ");
    const outside = run.map((w) => w.word).filter((w) => !ALLOWED_ENGLISH.has(w.toLowerCase()));
    if (outside.length) found.push({ phrase, outside });
  }
  return found;
}

/** Copy candidates on one line: JSX text nodes and string literals. */
function candidates(line) {
  const stripped = line.replace(NON_COPY_ATTRS, " ");
  const out = [];
  for (const re of [JSX_TEXT, LITERAL]) {
    const rx = new RegExp(re.source, "g");
    let m;
    while ((m = rx.exec(stripped))) {
      const raw = re === LITERAL ? m[0].slice(1, -1) : m[1];
      if (TELUGU.test(raw)) out.push(raw);
    }
  }
  return out;
}

/** Every finding on the money surfaces, stable-sorted. */
export function scanMoneyCopy({ root = path.join(ROOT, "src") } = {}) {
  const findings = [];
  for (const rel of MONEY_FILES) {
    const file = path.join(root, rel.replace(/^src\//, ""));
    if (!fs.existsSync(file)) {
      throw new Error(`i18n-money-copy: scope file missing: ${rel}`);
    }
    fs.readFileSync(file, "utf8")
      .split("\n")
      .forEach((line, i) => {
        for (const text of candidates(line)) {
          for (const run of mixedRuns(text)) {
            findings.push({
              file: rel,
              line: i + 1,
              phrase: run.phrase,
              outside: run.outside,
              text: text.trim().slice(0, 120),
            });
          }
        }
      });
  }
  return findings;
}

export const baselinePath = () => path.join(ROOT, "scripts/fixtures/i18n-money-copy-baseline.json");
export const findingKey = (f) => `${f.file}|${f.phrase}`;

/**
 * Rejected vocabulary forms, enforced on the same money surfaces.
 *
 * docs/telugu-vocabulary.json is Cherry's decision file and holds the chosen and
 * rejected forms. The browser spec tests/te-vocabulary-surfaces.spec.ts pins a
 * second list in its GONE array, and the two lists do not agree: four of the
 * seven GONE patterns have a rejected form in the JSON, and three (సెర్చ్,
 * అభ్యర్థన, మొబైల్) are GONE-only. Those three are listed in
 * scripts/fixtures/vocabulary-spec-only.json rather than added to the JSON,
 * because adding a rejected form to that file is a vocabulary decision and not
 * an engineering one.
 *
 * This file is a temporary, created 2026-12-17. It can be deleted, along with the
 * loop over specOnly.rejected below, once Cherry accepts the three forms into
 * docs/telugu-vocabulary.json.
 *
 * This check enforces the union on the money files only. Enforcing the
 * GONE-only three across the whole tree would fail on files outside this
 * patch's scope, which is a decision for the owner of the vocabulary rather than
 * for whoever is writing the copy pass.
 */
export function rejectedFormHits({ root = path.join(ROOT, "src"), repo = path.resolve(ROOT, "..") } = {}) {
  const vocabulary = JSON.parse(fs.readFileSync(path.join(repo, "docs", "telugu-vocabulary.json"), "utf8"));
  const specOnly = JSON.parse(fs.readFileSync(path.join(ROOT, "scripts", "fixtures", "vocabulary-spec-only.json"), "utf8"));
  const forms = [];
  for (const word of vocabulary.words || []) {
    for (const rejected of word.rejected || []) forms.push({ form: rejected, chosen: word.chosen, source: "docs/telugu-vocabulary.json" });
  }
  for (const form of specOnly.rejected || []) forms.push({ form, chosen: null, source: "te-vocabulary-surfaces.spec.ts GONE" });
  const hits = [];
  for (const rel of MONEY_FILES) {
    const file = path.join(root, rel.replace(/^src\//, ""));
    if (!fs.existsSync(file)) continue;
    fs.readFileSync(file, "utf8").split("\n").forEach((line, i) => {
      for (const { form, chosen, source } of forms) {
        if (line.includes(form)) hits.push({ file: rel, line: i + 1, form, chosen, source });
      }
    });
  }
  return { hits, formCount: forms.length };
}
