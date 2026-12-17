import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { ALLOWED_ENGLISH } from "./i18n-audit.mjs";

/**
 * Guard: a test that pins an English word against Telugu copy.
 *
 * The vocabulary sweeps move Telugu copy to settled words, and a spec that
 * asserts the English phrase the copy used to carry fails only at gate time -
 * four times in one night, one gate run each. This scan finds that shape in the
 * suites themselves, so it is caught at review time instead.
 *
 * Two shapes are scanned:
 *   backend  `"<keyword>" in <expr>` on a line that mentions telugu
 *   frontend `toContainText`/`getByRole(...,{name})`/`getByLabel` arguments
 *            that contain Telugu script
 *
 * A Latin word inside such a keyword or argument is a hit unless
 * scripts/i18n-audit.mjs lists it as everyday English. Hits are compared with
 * scripts/fixtures/i18n-assertion-baseline.json: new hits fail, and a baseline
 * entry that has disappeared also fails, so the list can only shrink.
 *
 * The second guard covers the same class from the other side: a locator that
 * finds a control by a Telugu sentence the app no longer renders. The sweep
 * reworded the register submit button and three specs kept the old sentence, so
 * the gate spent a run on it. Every Telugu literal passed to a locator must
 * appear in frontend/src or backend, ignoring `${...}` segments and \uXXXX
 * escapes; the entries that do not are baselined in
 * scripts/fixtures/i18n-telugu-locator-baseline.json and can only shrink.
 * Locate a control by a stable handle (role plus a name, or a test id) instead.
 *
 * The third guard covers Telugu written in Latin letters, which the /safety page
 * shipped six of. src/lib/api.ts already knows the shape as ROMAN_TELUGU, but it
 * only uses it to reject a payload string as a display message, so copy stored as
 * data never passes through it. This test reads that same pattern out of api.ts
 * and applies it to every Telugu-bearing string literal in src/ and backend/. No
 * baseline: the set is small, and a baseline would freeze the defect.
 *
 * The last check is a report, not a guard: member-facing Telugu strings that
 * carry three or more Latin words the site does not keep, and a real share of
 * the sentence in Latin. It warns and never fails, because which words stay
 * English is a copy decision. Run `node scripts/i18n-assertion-guard.test.mjs
 * --english-report` for the list.
 *
 * Regenerate deliberately with: node scripts/i18n-assertion-guard.test.mjs --update
 */

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const REPO = path.resolve(ROOT, "..");
const BASELINE = path.join(ROOT, "scripts/fixtures/i18n-assertion-baseline.json");

const TELUGU = /[\u0C00-\u0C7F]/;
const LATIN = /[A-Za-z][A-Za-z'-]*/g;

const read = (p) => fs.readFileSync(p, "utf8");

function walk(dir, match) {
  const out = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      if (entry.name === "node_modules" || entry.name.startsWith(".")) continue;
      out.push(...walk(full, match));
    } else if (match(entry.name)) {
      out.push(full);
    }
  }
  return out;
}

function outsideAllowList(text) {
  return (text.match(LATIN) || []).filter((w) => !ALLOWED_ENGLISH.has(w.toLowerCase()));
}

/** Backend: `"keyword" in <expr mentioning telugu>` on one line. */
function scanBackend() {
  const hits = [];
  const files = [
    ...walk(path.join(REPO, "backend"), (n) => n.startsWith("test_") && n.endsWith(".py")),
    ...walk(path.join(REPO, "backend", "tests"), (n) => n.endsWith(".py")),
  ];
  for (const file of files) {
    read(file).split("\n").forEach((line, i) => {
      if (!/telugu/i.test(line)) return;
      const re = /"([^"]{2,80})"\s+(?:not\s+)?in\s+/g;
      let m;
      while ((m = re.exec(line))) {
        const keyword = m[1];
        if (TELUGU.test(keyword)) continue; // a Telugu phrase is the sturdy shape
        for (const word of outsideAllowList(keyword)) {
          hits.push({ file: path.relative(REPO, file), line: i + 1, word, keyword });
        }
      }
    });
  }
  return hits;
}

/** Frontend: a Telugu-bearing argument to a copy assertion or a role name. */
function scanFrontend() {
  const hits = [];
  const files = [
    ...walk(path.join(ROOT, "tests"), (n) => n.endsWith(".spec.ts")),
    ...walk(path.join(ROOT, "scripts"), (n) => n.endsWith(".test.mjs")),
  ];
  const call = /\b(?:toContainText|getByLabel|getByRole)\(([\s\S]{0,240}?)\)/g;
  for (const file of files) {
    const source = read(file);
    let m;
    while ((m = call.exec(source))) {
      const args = m[1];
      const literals = args.match(/'[^']*'|"[^"]*"|`[^`]*`/g) || [];
      for (const literal of literals) {
        const text = literal.slice(1, -1);
        if (!TELUGU.test(text)) continue;
        for (const word of outsideAllowList(text)) {
          const line = source.slice(0, m.index).split("\n").length;
          hits.push({ file: path.relative(REPO, file), line, word, keyword: text.slice(0, 80) });
        }
      }
    }
  }
  return hits;
}

const key = (h) => `${h.file}|${h.word}`;

function scan() {
  const all = [...scanBackend(), ...scanFrontend()];
  const seen = new Map();
  for (const hit of all) if (!seen.has(key(hit))) seen.set(key(hit), hit);
  return [...seen.values()].sort((a, b) => key(a).localeCompare(key(b)));
}

if (process.argv.includes("--update")) {
  fs.mkdirSync(path.dirname(BASELINE), { recursive: true });
  fs.writeFileSync(BASELINE, JSON.stringify(scan().map(({ file, word, keyword }) => ({ file, word, keyword })), null, 2) + "\n");
  console.log(`baseline written: ${scan().length} entries -> ${path.relative(ROOT, BASELINE)}`);
  process.exit(0);
}

test("no new test pins an English word against Telugu copy", () => {
  const baseline = new Map(
    JSON.parse(read(BASELINE)).map((entry) => [`${entry.file}|${entry.word}`, entry]),
  );
  const hits = scan();
  const added = hits.filter((h) => !baseline.has(key(h)));
  const fixed = [...baseline.keys()].filter((k) => !hits.some((h) => key(h) === k));

  assert.deepEqual(
    added.map((h) => `${h.file}:${h.line} "${h.word}" in "${h.keyword}"`),
    [],
    "a test asserts English against Telugu copy; assert the settled Telugu word or the meaning instead",
  );
  assert.deepEqual(
    fixed,
    [],
    "these baseline entries no longer reproduce: remove them with --update so the list stays honest",
  );
});

const TELUGU_LOCATOR_BASELINE = path.join(ROOT, "scripts/fixtures/i18n-telugu-locator-baseline.json");

/**
 * The locator scan above only sees a literal handed to a locator. A spec can
 * pin the same copy through an equality matcher instead -
 * `expect(await page.locator('h1').allTextContents()).toEqual(['<old sentence>'])`
 * - and the scan above stays green. That is how the home h1 stayed pinned in
 * wedding-preview.spec.ts while the guard passed. This scan closes that shape:
 * a Telugu literal compared with a text-ish expression, where the app no longer
 * renders it.
 *
 * Negative assertions are the opposite of a stale pin (they name copy the page
 * must NOT show), so `.not` is skipped. A rendered string is often assembled
 * from several source literals - the h1 is two of them joined by a <br> - so a
 * literal is judged piece by piece at ${...} and sentence boundaries.
 */
const TEXT_MATCHER = /\b(?:toEqual|toStrictEqual|toBe|toMatch|toContain|toEqualText)\s*\(/g;
const TEXT_RECEIVER = /allTextContents|innerText|textContent|\.text\(\)|\bh1\b/;

function scanTextAssertions() {
  const hay = appCopy();
  const hits = [];
  for (const file of walk(path.join(ROOT, "tests"), (n) => /\.(ts|mjs)$/.test(n))) {
    const source = decodeEscapes(read(file));
    let m;
    while ((m = TEXT_MATCHER.exec(source))) {
      const before = source.slice(Math.max(0, m.index - 260), m.index);
      if (!TEXT_RECEIVER.test(before)) continue;
      if (/\.\s*not\s*\.?\s*$/.test(before)) continue;
      const close = source.indexOf(")", m.index);
      const args = source.slice(m.index, close === -1 ? source.length : close + 1);
      for (const literal of args.match(/'[^']*'|"[^"]*"|`[^`]*`/g) || []) {
        const text = literal.slice(1, -1);
        if (!TELUGU.test(text)) continue;
        const pieces = text
          .split(/\$\{[^}]*\}/)
          .flatMap((part) => part.split(/(?<=\.)\s*/))
          .map(flatten)
          .filter((piece) => TELUGU.test(piece) && piece.trim());
        if (!pieces.length || pieces.every((piece) => hay.includes(piece))) continue;
        const line = source.slice(0, m.index).split("\n").length;
        hits.push({ file: path.relative(REPO, file), line, literal: text.slice(0, 120) });
      }
    }
  }
  return hits;
}

test("no test asserts rendered Telugu the app no longer renders", () => {
  assert.deepEqual(
    scanTextAssertions().map((h) => `${h.file}:${h.line} asserted literal "${h.literal}"`),
    [],
    "a test asserts Telugu copy the app no longer renders; assert a stable handle or the settled copy instead",
  );
});


function decodeEscapes(text) {
  return text.replace(/\\u\{?([0-9a-fA-F]{4})\}?/g, (m, hex) => String.fromCharCode(parseInt(hex, 16)));
}

const flatten = (text) => text.replace(/\s+/g, " ");

function appCopy() {
  const files = [
    ...walk(path.join(ROOT, "src"), (n) => /\.(ts|tsx|mjs|js|jsx)$/.test(n)),
    ...walk(path.join(REPO, "backend"), (n) => n.endsWith(".py")),
  ];
  const raw = files.map(read).join("\n");
  return flatten(raw) + "\n" + flatten(decodeEscapes(raw));
}

/** A Telugu literal handed to a locator that the app no longer renders. */
function scanTeluguLocators() {
  const hay = appCopy();
  const call = /\b(?:toContainText|toHaveText|getByText|getByLabel|getByPlaceholder|getByTitle|getByAltText|getByRole|locator|filter)\(([\s\S]{0,240}?)\)/g;
  const hits = [];
  for (const file of walk(path.join(ROOT, "tests"), (n) => /\.(ts|mjs)$/.test(n))) {
    const source = decodeEscapes(read(file));
    let m;
    while ((m = call.exec(source))) {
      // A regex locator pins copy as hard as a quoted one, and it was invisible
      // here: getByRole("button", { name: /Vendor request పంపండి/ }) kept passing
      // after that button was renamed, and three browser shards found it instead.
      const literals = m[1].match(/'[^']*'|"[^"]*"|`[^`]*`|\/(?:[^\/\\\n]|\\.)+\/[gimsuy]*/g) || [];
      for (const literal of literals) {
        const isRegex = literal.startsWith("/");
        const text = isRegex ? literal.slice(1, literal.lastIndexOf("/")) : literal.slice(1, -1);
        if (!TELUGU.test(text)) continue;
        if (isRegex) {
          // A `.not` assertion names copy the page must NOT render, so it is the
          // opposite of a stale locator.
          if (/\.\s*not\s*\.?\s*$/.test(source.slice(Math.max(0, m.index - 14), m.index))) continue;
          // Judge each alternative separately, and take the runs from the raw
          // alternative so that a wildcard splits them: /గోప్యత.*ఎక్స్‌పోర్ట్/ is
          // two needles, not one string with a dot in the middle.
          const alternatives = text.split("|");
          const telugu = alternatives.filter((alt) => TELUGU.test(alt));
          if (!telugu.length) continue;
          const judged = telugu.map((alt) => {
            const unescaped = alt.replace(/\\(.)/g, "$1");
            // A number or a currency mark in a locator is a value the app
            // interpolates (₹{price} చెల్లించండి, {n} సరిపోలే ప్రొఫైల్స్), not
            // copy, so the literal cannot be compared to the source as text.
            if (/[0-9₹$%]/.test(unescaped)) return { needle: unescaped.trim(), ok: true };
            const hasWildcard = /[.*+?^$(){}[\]]/.test(unescaped);
            if (!hasWildcard) return { needle: unescaped.trim(), ok: hay.includes(unescaped.trim()) };
            // A wildcard splits the pattern into fragments the app must render
            // as they are; the fragments are the needles, not the whole regex.
            const runs = (unescaped.match(/[\u0C00-\u0C7F][\u0C00-\u0C7F\s\u200c\u200d]*/g) || []).map((run) => run.trim()).filter((run) => run.length > 3);
            return { needle: runs.join(" + "), ok: runs.length > 0 && runs.every((run) => hay.includes(run)) };
          });
          if (judged.some((entry) => entry.ok)) continue;
          const regexLine = source.slice(0, m.index).split("\n").length;
          hits.push({ file: path.relative(REPO, file), line: regexLine, literal: literal.slice(0, 120) });
          continue;
        }
        // A count, a platform name or a label assembled at runtime is not a
        // stale sentence: judge each piece the app does supply.
        const pieces = text.split(/\$\{[^}]*\}/).map(flatten).filter((piece) => TELUGU.test(piece) && piece.trim());
        if (!pieces.length || pieces.every((piece) => hay.includes(piece))) continue;
        const line = source.slice(0, m.index).split("\n").length;
        hits.push({ file: path.relative(REPO, file), line, literal: text.slice(0, 120) });
      }
    }
  }
  const seen = new Map();
  for (const hit of hits) {
    const k = `${hit.file}|${hit.literal}`;
    if (!seen.has(k)) seen.set(k, hit);
  }
  return [...seen.values()].sort((a, b) => `${a.file}|${a.literal}`.localeCompare(`${b.file}|${b.literal}`));
}

if (process.argv.includes("--update-locators")) {
  fs.mkdirSync(path.dirname(TELUGU_LOCATOR_BASELINE), { recursive: true });
  const entries = scanTeluguLocators().map(({ file, literal }) => ({ file, literal }));
  fs.writeFileSync(TELUGU_LOCATOR_BASELINE, JSON.stringify(entries, null, 2) + "\n");
  console.log(`baseline written: ${entries.length} entries -> ${path.relative(ROOT, TELUGU_LOCATOR_BASELINE)}`);
  process.exit(0);
}

test("no test locates a control by Telugu copy the app no longer renders", () => {
  const baseline = new Map(
    JSON.parse(read(TELUGU_LOCATOR_BASELINE)).map((entry) => [`${entry.file}|${entry.literal}`, entry]),
  );
  const hits = scanTeluguLocators();
  const k = (h) => `${h.file}|${h.literal}`;
  const added = hits.filter((h) => !baseline.has(k(h)));
  const fixed = [...baseline.keys()].filter((entry) => !hits.some((h) => k(h) === entry));

  assert.deepEqual(
    added.map((h) => `${h.file}:${h.line} locator literal "${h.literal}"`),
    [],
    "a locator pins Telugu copy the app does not render; find the control by a stable handle instead",
  );
  assert.deepEqual(
    fixed,
    [],
    "these baseline entries no longer reproduce: remove them with --update-locators so the list stays honest",
  );
});

const ROMAN_SOURCE = path.join(ROOT, "src/lib/api.ts");

/**
 * Words that only turn up in copy, not in the payload strings api.ts screens.
 * Kept here rather than in api.ts so the runtime fallback check does not change
 * behaviour: "chusi", "appudu" and "vere" were romanised on the tree while
 * api.ts's list passed them.
 */
const ROMAN_COPY_EXTRA = JSON.parse(
  read(path.join(ROOT, "scripts/fixtures/romanised-telugu-copy-words.json")),
).words;

function romanTelugu() {
  const source = read(ROMAN_SOURCE);
  const match = source.match(/const ROMAN_TELUGU = \/(.+)\/([a-z]*);/);
  assert.ok(match, "ROMAN_TELUGU is no longer declared in src/lib/api.ts");
  const extra = ROMAN_COPY_EXTRA.map((word) => `\\b${word}\\b`).join("|");
  return new RegExp(`(?:${match[1]}|${extra})`, match[2]);
}

/** Telugu written in Latin letters, inside a string that also carries Telugu. */
function scanRomanised() {
  const roman = romanTelugu();
  const files = [
    ...walk(path.join(ROOT, "src"), (n) => /\.(ts|tsx|mjs|js|jsx)$/.test(n)),
    ...walk(path.join(REPO, "backend"), (n) => n.endsWith(".py")),
  ];
  const hits = [];
  for (const file of files) {
    const source = read(file);
    const literal = /'([^'\\\n]{0,600})'|"([^"\\\n]{0,600})"|`([^`\\]{0,600})`/g;
    let m;
    while ((m = literal.exec(source))) {
      const text = m[1] ?? m[2] ?? m[3];
      if (!text || !TELUGU.test(text)) continue;
      const word = text.match(roman);
      if (!word) continue;
      // A command or an identifier that happens to contain a Telugu word is not
      // copy: /link MEE-TSAP-ID matched "mee" before this check existed.
      const at = text.indexOf(word[0]);
      if (text[at - 1] === "-" || text[at + word[0].length] === "-") continue;
      // A comment or a docstring is developer text, not copy a member reads.
      // Skip a literal that sits on a comment line or inside a triple-quoted
      // block: rewriting comments into Telugu would make the code worse, not
      // the site better.
      const lineStart = source.lastIndexOf("\n", m.index) + 1;
      const lineEnd = source.indexOf("\n", m.index);
      const lineText = source.slice(lineStart, lineEnd === -1 ? source.length : lineEnd);
      if (lineText.trimStart().startsWith("#")) continue;
      const before = source.slice(0, m.index);
      const inTripleDouble = (before.match(/"""/g) || []).length % 2 === 1;
      const inTripleSingle = (before.match(/'''/g) || []).length % 2 === 1;
      if (inTripleDouble || inTripleSingle) continue;
      const line = source.slice(0, m.index).split("\n").length;
      hits.push({ file: path.relative(REPO, file), line, word: word[0], text: text.replace(/\s+/g, " ").slice(0, 110) });
    }
  }
  return hits.sort((a, b) => `${a.file}:${a.line}`.localeCompare(`${b.file}:${b.line}`));
}

test("no copy mixes Telugu script with Telugu written in Latin letters", () => {
  const hits = scanRomanised();
  assert.deepEqual(
    hits.map((h) => `${h.file}:${h.line} "${h.word}" in "${h.text}"`),
    [],
    "this string is part copy in Telugu and part Telugu spelled in Latin letters; write the whole sentence in Telugu",
  );
});

/** Brands, identifiers and units a Telugu reader expects to stay in Latin. */
const LATIN_ALSO_FINE = new Set([
  "tsap", "manavivaha", "mana", "vivaha", "whatsapp", "telegram", "instagram",
  "razorpay", "google", "android", "ios", "pwa", "kyc", "pan", "gst", "utr", "qr",
  "api", "sms", "hd", "jpg", "jpeg", "png", "webp", "pdf", "upi", "inr", "ref",
  "env", "http", "https", "www", "com", "in", "otp", "id", "ifsc", "cvv", "seo",
  "cms", "ttl", "utc", "ist", "url", "csv", "json", "html", "cdn", "vip",
]);

/** Staff consoles are not member copy; a Latin-heavy control screen is fine. */
const STAFF_ONLY = [
  "components/control", "components/AdminOps", "components/AdsConsole",
  "components/AstroConsole", "components/BureauWorkspaceConsole",
  "components/ChannelsConsole", "components/ContentConsole", "components/DataTools",
  "components/WANumbersConsole", "/admin/", "/control/", "/owner/",
];

const LATIN_WORD = /[A-Za-z]{3,}/g;

/** Telugu copy with a sentence's worth of English sitting inside it. */
function scanEnglishInTelugu() {
  const files = walk(path.join(ROOT, "src"), (n) => /\.(ts|tsx)$/.test(n))
    .filter((file) => !STAFF_ONLY.some((part) => file.includes(part)));
  const hits = [];
  for (const file of files) {
    const source = read(file);
    const literal = /'([^'\\\n]{0,600})'|"([^"\\\n]{0,600})"|`([^`\\]{0,600})`/g;
    let m;
    while ((m = literal.exec(source))) {
      const text = m[1] ?? m[2] ?? m[3];
      if (!text || !TELUGU.test(text)) continue;
      // Code inside ${...} is not prose: interpolations were most of the noise.
      const prose = text.replace(/\$\{[^}]*\}/g, " ");
      const latin = (prose.match(LATIN_WORD) || []).map((word) => word.toLowerCase());
      const extra = [...new Set(latin)].filter(
        (word) => !ALLOWED_ENGLISH.has(word) && !LATIN_ALSO_FINE.has(word),
      );
      const words = Math.max(1, prose.split(/\s+/).length);
      const share = latin.length / words;
      // A Telugu sentence with English in it is the problem. An English
      // paragraph that happens to quote one Telugu word is not.
      if (extra.length < 3 || share < 0.25 || share > 0.6) continue;
      const line = source.slice(0, m.index).split("\n").length;
      hits.push({ file: path.relative(REPO, file), line, extra, text: text.replace(/\s+/g, " ").slice(0, 110) });
    }
  }
  return hits.sort((a, b) => `${a.file}:${a.line}`.localeCompare(`${b.file}:${b.line}`));
}

if (process.argv.includes("--english-report")) {
  const report = scanEnglishInTelugu();
  console.log(`${report.length} member-facing Telugu string(s) carry Latin words the site does not keep`);
  for (const hit of report) console.log(`${hit.file}:${hit.line}  [${hit.extra.slice(0, 6).join(", ")}]  ${hit.text}`);
  process.exit(0);
}

test("English sitting inside Telugu copy is reported, never failed", () => {
  const hits = scanEnglishInTelugu();
  if (!hits.length) return;
  const sample = hits.slice(0, 8).map((h) => `${h.file}:${h.line} [${h.extra.slice(0, 4).join(", ")}]`);
  console.warn(
    `${hits.length} member-facing Telugu string(s) carry Latin words outside ALLOWED_ENGLISH. ` +
      `This is a copy decision, not a failure. Sample: ${sample.join("; ")}. ` +
      `Full list: node scripts/i18n-assertion-guard.test.mjs --english-report`,
  );
});
