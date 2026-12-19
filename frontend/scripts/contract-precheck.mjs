/**
 * Contract precheck: read a diff before the gate does, and name the contract it touches.
 *
 * Both failures this exists for were the same shape: a change that was right in
 * itself and wrong about an invariant the repo already enforces in a machine-
 * readable place. A guard catching it afterwards is a second round of work; this
 * catches it while the diff is still open.
 *
 * It is deliberately not clever. It does not judge the change and it cannot fail
 * a build by default: it looks for the kinds of edit an invariant cares about and
 * prints which file owns that invariant, so the author reads the contract instead
 * of discovering it when a gate goes red. `--strict` exits 1 when anything is
 * listed, for anyone who wants it as a pre-commit gate.
 *
 * Usage:
 *   node scripts/contract-precheck.mjs                  # staged diff, else working tree
 *   node scripts/contract-precheck.mjs --patch f.diff   # a patch file
 *   node scripts/contract-precheck.mjs --strict
 * Exit codes: 0 nothing listed (or listed without --strict), 1 listed with --strict, 2 bad input.
 */
import fs from "node:fs";
import path from "node:path";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const argv = process.argv.slice(2);
const strict = argv.includes("--strict");
const at = argv.indexOf("--patch");

let diff;
if (at !== -1) {
  const file = argv[at + 1];
  if (!file) {
    console.error("contract precheck: --patch needs a file");
    process.exit(2);
  }
  diff = fs.readFileSync(file, "utf8");
} else {
  const git = (...args) => {
    try {
      return execFileSync("git", args, { cwd: ROOT, encoding: "utf8" });
    } catch {
      return "";
    }
  };
  diff = git("diff", "--cached");
  if (!diff.trim()) diff = git("diff");
}

/** Parse a unified diff into per-file records: new-ness, and added lines with their line numbers. */
function parseDiff(text) {
  const files = [];
  let current = null;
  let lineNo = 0;
  for (const line of text.split("\n")) {
    if (line.startsWith("+++ ")) {
      const target = line.slice(4).trim();
      if (target === "/dev/null") {
        current = null;
        continue;
      }
      const raw = target.replace(/^b\//, "");
      // A diff can be rooted at the repo rather than at frontend/. Keep both, so a
      // path from either surface finds the file on disk and matches a rule.
      const local = raw.startsWith("frontend/") ? raw.slice("frontend/".length) : raw;
      current = { file: raw, local, isNew: false, added: [] };
      files.push(current);
      continue;
    }
    if (line.startsWith("--- ")) continue;
    if (line.startsWith("new file mode")) {
      if (current) current.isNew = true;
      continue;
    }
    if (!current) continue;
    const hunk = /^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@/.exec(line);
    if (hunk) {
      lineNo = Number(hunk[1]);
      continue;
    }
    if (line.startsWith("+")) {
      current.added.push({ line: lineNo, text: line.slice(1) });
      lineNo += 1;
    } else if (line.startsWith(" ")) {
      lineNo += 1;
    }
  }
  return files.filter((f) => f.added.length > 0 || f.isNew);
}

const files = parseDiff(diff);
const reads = (record) => {
  for (const candidate of [record.local, record.file]) {
    const full = path.join(ROOT, candidate);
    if (fs.existsSync(full)) return fs.readFileSync(full, "utf8");
  }
  return "";
};
const TEST_LIKE = [".test.mjs", ".test.js", ".test.cjs", ".spec.mjs", ".spec.ts"];
const isTestLike = (file) => TEST_LIKE.some((suffix) => file.endsWith(suffix));

/**
 * Each rule: does this file's change look like the kind of edit a contract cares
 * about, and which contract. `place` is where a person reads the rule itself.
 */
const RULES = [
  {
    id: "second-heading",
    hit: (record, added) =>
      record.local.endsWith(".tsx") &&
      added.some((l) => /<h1[ >]/.test(l.text)) &&
      (added.some((l) => l.text.includes("<SceneStage")) || reads(record).includes("<SceneStage")),
    say: () => "adds an <h1> to a page that also renders <SceneStage>",
    contract: "scripts/route-frame.test.mjs",
    what: "EXCLUSIVE_STATE lists the routes allowed a second heading, each with a reason, and fails an entry that stops being true.",
    place: "the map at scripts/route-frame.test.mjs:115",
  },
  {
    id: "new-test-file",
    hit: (record) => isTestLike(record.local),
    say: () => "adds a test",
    contract: "scripts/gate-parity.mjs",
    what: "every test file must be reachable from a gate; a test no script runs is coverage that catches nothing.",
    place: "add it to the script that owns it, then break the subject once and watch it fail",
  },
  {
    id: "new-route",
    hit: (record, added, isNew) => isNew && /^src\/app\/.*\/(page|route)\.(tsx?|jsx?)$/.test(record.local),
    say: () => "adds a route",
    contract: "scripts/locale-path.test.mjs, scripts/sitemap-dates.test.mjs, scripts/dynamic-route-metadata.test.mjs, scripts/search-robots.test.mjs",
    what: "a route has a locale path, a sitemap entry with a real date, metadata, and a robots rule.",
    place: "the sibling route the new one is modelled on, and the four guards that read it",
  },
  {
    id: "new-api-route",
    hit: (record, added, isNew) => isNew && /^src\/app\/api\/.*\/route\.(tsx?|jsx?)$/.test(record.local),
    say: () => "adds an API route",
    contract: "scripts/api-client.test.mjs, scripts/observability-proxy.test.mjs, scripts/safe-media-path.test.mjs",
    what: "every API path the frontend calls exists on the backend, and media paths stay inside their root.",
    place: "the guards named above, and the backend route the client will call",
  },
  {
    id: "scripts-changed",
    hit: (record) => record.local === "package.json",
    say: () => "package.json scripts changed",
    contract: "scripts/gate-parity.mjs, scripts/gate-scope.mjs",
    what: "a script key is only a gate if a gate reaches it, and a covered file needs a browser test.",
    place: "run `npm run test:static` and `node scripts/gate-parity.mjs` before pushing",
  },
  {
    id: "new-component",
    hit: (record, added, isNew) => isNew && /^src\/components\/.*\.tsx$/.test(record.local),
    say: () => "adds a component",
    contract: "scripts/component-coverage.test.mjs",
    what: "no component is written and then forgotten: it must be imported by the app or by a test.",
    place: "the import that makes it live, or the reason it should not exist yet",
  },
  {
    id: "new-required-control",
    hit: (record, added) =>
      /\.tsx$/.test(record.local) &&
      added.some((l) => /<(input|select|textarea)\b/.test(l.text) && /\brequired\b/.test(l.text)),
    say: () => "adds a required form control",
    contract: "scripts/a11y-static.test.mjs, scripts/directory-schema.test.mjs",
    what: "a required control needs a label, an error message and a field in the schema, and the schema is checked in both directions.",
    place: "the schema entry and the a11y guard, before the field is wired",
  },
  {
    id: "new-media",
    hit: (record, added, isNew) => isNew && /\.(png|jpe?g|webp|avif|mp4|webm|svg)$/.test(record.local),
    say: () => "adds a media asset",
    contract: "scripts/media-layout.test.mjs, scripts/safe-media-path.test.mjs",
    what: "the asset carries its intrinsic size and is referenced by a path that stays inside the media root.",
    place: "the ratio the component reserves, and the guard that reads the path",
  },
  {
    id: "metadata-change",
    hit: (record, added) => /\.tsx?$/.test(record.local) && added.some((l) => /export const metadata|generateMetadata/.test(l.text)),
    say: () => "changes page metadata",
    contract: "scripts/cms-title.test.mjs, scripts/dynamic-route-metadata.test.mjs",
    what: "titles come from one source and every dynamic route produces one; a literal title is a second source.",
    place: "the title helper the neighbouring routes use",
  },
];

const hits = [];
for (const record of files) {
  for (const rule of RULES) {
    if (!rule.hit(record, record.added, record.isNew)) continue;
    hits.push({
      file: record.file,
      line: record.added[0]?.line ?? 0,
      say: rule.say(record),
      contract: rule.contract,
      what: rule.what,
      place: rule.place,
    });
  }
}

console.log(`contract precheck: ${files.length} file(s) changed, ${hits.length} touch a contract this repo enforces\n`);
for (const hit of hits) {
  console.log(`  ${hit.file}:${hit.line}  ${hit.say}`);
  console.log(`    contract  ${hit.contract}`);
  console.log(`    what      ${hit.what}`);
  console.log(`    read      ${hit.place}\n`);
}
if (!hits.length) console.log("  nothing here touches a contract this repo enforces.\n");

process.exit(strict && hits.length ? 1 : 0);
