#!/usr/bin/env node
/**
 * A clean merge is not a valid tree. This asks whether the file still parses.
 *
 * What happened, so this file carries its own reason for existing: on 2026-12-26, at
 * 3ed0461a, frontend/src/app/(telugu)/register/page-client.tsx had
 *
 *     line 44  import {
 *     line 45  import { focusFieldFromSummary as focusSummaryLine } from "@/lib/summary-focus.mjs";
 *     line 46    BLOOD_GROUPS,
 *
 * A multi-line named import had a whole import statement spliced between its opening
 * brace and its first name. Two branches each added a line at the same anchor and BOTH
 * MERGES REPORTED CLEAN, because git's merge is a text operation with no knowledge of
 * the language. next build died, and eleven of the twelve gate checks were that one
 * parse error wearing eleven names: eight responsive shards, WCAG, real-browser QA and
 * the container contract each reported "Playwright did not produce a JSON report, so
 * this shard's coverage is unknown" - unmeasured, not failing on merits. The class
 * question is not "did the merge succeed" but "does the tree still parse", and this is
 * the cheapest place to ask it.
 *
 * Two modes, and it says which one it ran:
 *
 *   typescript   typescript is already a devDependency of this package, so when it
 *                resolves, every file is parsed and every syntax error is reported -
 *                not only imports, the whole class a clean merge can produce. This is
 *                the mode the gate runs.
 *   splice-only  when typescript does not resolve (a hand run without npm install),
 *                the one rule that needs no parser runs instead: a static import
 *                statement sitting inside a named-import block, or straight after an
 *                opening bracket. Narrower on purpose - it cannot report a syntax error
 *                that is not an import - and it cannot false-positive on a top-level
 *                import after a component, which the wider brace-counting version did
 *                on three files of this very repo. It prints a line saying so.
 *
 * No dependency is added: typescript is already in devDependencies (5.9.3).
 *
 * Usage:
 *
 *   node scripts/check-imports.mjs                 parse src/ - the form the gate runs
 *   node scripts/check-imports.mjs a.tsx b.ts      exactly these files: a batch, or one
 *   node scripts/check-imports.mjs --json          machine-readable, with the mode
 *
 * Exit codes: 0 clean, 1 findings, 2 a full run that scanned nothing (blind), 3 usage,
 * 4 the parser is missing so the guard refuses to guess (see the fallback below - 4 is not 3,
 * because 3 already means usage and two different failures should not share a code).
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const SOURCE_FILE = /\.(?:[cm]?[jt]sx?)$/;
const SKIP_DIRS = new Set(["node_modules", ".next", "dist", "build", "out", "coverage", ".git", "playwright-report", "test-results"]);

let typescript = null;
try {
  typescript = (await import("typescript")).default ?? null;
} catch {
  typescript = null;
}

const SCRIPT_KINDS = {
  ".ts": "TS",
  ".mts": "TS",
  ".cts": "TS",
  ".tsx": "TSX",
  ".js": "JS",
  ".mjs": "JS",
  ".cjs": "JS",
  ".jsx": "JSX",
};

/* A whole static import statement, anchored at the keyword. A bare `import {` cannot
 * match: the shape needs the closing brace and the `from "..."`, which is what keeps the
 * word "import" in prose, in JSX text and in a template out of the findings. */
const STATIC_IMPORT =
  /^import\s+(?:type\s+)?(?:\{[^}]*\}|[A-Za-z_$][\w$]*(?:\s*,\s*\{[^}]*\})?|\*\s*as\s+[A-Za-z_$][\w$]*)\s*from\s*["']/;
const SIDE_EFFECT_IMPORT = /^import\s*["']/;

const lineAt = (text, index) => text.slice(0, index).split("\n").length;

const flatten = (message) => {
  if (typeof message === "string") return message;
  if (message && typeof message.messageText === "string") return flatten(message.messageText);
  if (message && Array.isArray(message.next)) return message.next.map(flatten).join(" ");
  return String(message);
};

/** Parse every file with the compiler already in devDependencies. */
export function parseFindings(text, file) {
  if (!typescript) return null;
  const kindName = SCRIPT_KINDS[path.extname(file).toLowerCase()] ?? "TS";
  const scriptKind = typescript.ScriptKind[kindName];
  const source = typescript.createSourceFile(file, text, typescript.ScriptTarget.Latest, false, scriptKind);
  const diagnostics = source.parseDiagnostics ?? [];
  const findings = diagnostics.map((diagnostic) => {
    const start = typeof diagnostic.start === "number" ? diagnostic.start : 0;
    const { line } = source.getLineAndCharacterOfPosition(start);
    return {
      file,
      line: line + 1,
      code: diagnostic.code,
      message: `does not parse: ${flatten(diagnostic.messageText)} (TS${diagnostic.code}). ` +
        "A merge reported clean and the file no longer parses; the build would die here, and every gate that needs a build would report an outage instead.",
    };
  });

  /* The compiler parses an import inside a block without complaint - it is a grammar
   * rule, not a syntax one - so the tree is asked directly. Every import declaration has
   * to be a direct child of the file; one found a level down is a splice, wherever the
   * anchor was. A top-level import that happens to sit after a component is a direct
   * child and stays clean, which is the case a brace counter got wrong. */
  const visit = (node, topLevel) => {
    if (typescript.isImportDeclaration(node) || typescript.isImportEqualsDeclaration(node)) {
      if (!topLevel) {
        const { line } = source.getLineAndCharacterOfPosition(node.getStart(source));
        findings.push({
          file,
          line: line + 1,
          message: "a static import statement is not a direct child of the file, so it sits inside a block; an import is legal only at the top level. " +
            "This is the shape a clean merge makes when two branches add a line at the same anchor.",
        });
      }
    }
    typescript.forEachChild(node, (child) => visit(child, false));
  };
  typescript.forEachChild(source, (child) => visit(child, true));
  return findings;
}

/** The no-compiler rule: the register shape, and an import straight after an opener. */
export function spliceFindings(text, file) {
  const findings = [];
  const pattern = /^[ \t]*import\b/gm;
  let match;
  while ((match = pattern.exec(text)) !== null) {
    const at = match.index + match[0].indexOf("import");
    const head = text.slice(at, at + 2000);
    if (!STATIC_IMPORT.test(head) && !SIDE_EFFECT_IMPORT.test(head)) continue;
    let i = at - 1;
    while (i >= 0 && /\s/.test(text[i])) i -= 1;
    const before = text[i];
    let why = null;
    if (before === "{") {
      const opener = text.slice(Math.max(0, i - 40), i);
      if (/\b(?:import|export)\s+(?:type\s+)?$/.test(opener)) why = "inside a named import or export block";
    } else if (before === "(" || before === "[") {
      why = `straight after an opening ${before}`;
    }
    if (!why) continue;
    findings.push({
      file,
      line: lineAt(text, at),
      message: `a static import statement ${why}; an import is legal only at the top level. ` +
        "This is the shape a clean merge makes when two branches add a line at the same anchor, and the register page at 3ed0461a was exactly this.",
    });
  }
  return findings;
}

export function scanSource(text, file = "<memory>") {
  const parsed = parseFindings(text, file);
  return parsed ?? spliceFindings(text, file);
}

export function scanFile(file) {
  return scanSource(fs.readFileSync(file, "utf8"), file);
}

function walk(dir, out) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    if (entry.isDirectory()) {
      if (SKIP_DIRS.has(entry.name)) continue;
      walk(path.join(dir, entry.name), out);
    } else if (SOURCE_FILE.test(entry.name)) {
      out.push(path.join(dir, entry.name));
    }
  }
  return out;
}

function main(argv) {
  const json = argv.includes("--json");
  const args = argv.filter((arg) => !arg.startsWith("--"));
  const unknown = argv.filter((arg) => arg.startsWith("--") && arg !== "--json");
  if (unknown.length) {
    console.error(`check-imports: unknown option ${unknown.join(", ")}`);
    return 3;
  }

  const explicit = args.length > 0;
  const files = [];
  for (const arg of args) {
    const absolute = path.resolve(process.cwd(), arg);
    if (!fs.existsSync(absolute)) {
      console.error(`check-imports: no such path: ${arg}`);
      return 3;
    }
    if (fs.statSync(absolute).isDirectory()) walk(absolute, files);
    else if (SOURCE_FILE.test(absolute)) files.push(absolute);
  }
  if (!explicit) walk(path.join(ROOT, "src"), files);

  const mode = typescript ? "typescript" : "splice-only";
  const findings = [];
  for (const file of files) findings.push(...scanSource(fs.readFileSync(file, "utf8"), file));

  if (json) {
    console.log(JSON.stringify({ mode, scanned: files.length, findings }, null, 2));
  } else {
    if (mode === "splice-only") {
      /* REFUSE RATHER THAN GUESS. Without the parser this rule cannot tell a template literal
       * from an import, and measured here it reports three files of this repo's own src as
       * findings. A guard that guesses is worse than a guard that says it could not look: the
       * guesses are ignored, and then the real ones are ignored with them. So a run that cannot
       * parse exits non-zero and names the missing dependency, and a lane whose environment has
       * no typescript gets told that instead of a green it did not earn. */
      console.error("check-imports: typescript did not resolve, so this guard cannot parse and will not guess. The named-import splice rule alone reports three files of this repo's own src as findings, which is why the fallback is refused rather than used. Install the frontend dependencies (npm install in frontend/) and re-run. Exit 4, distinct from the 3 that already means a path that is not there.");
      return 4;
    }
    for (const finding of findings) {
      const relative = path.relative(process.cwd(), finding.file) || finding.file;
      console.log(`::error file=${relative},line=${finding.line}::${finding.message}`);
      console.log(`${relative}:${finding.line}: ${finding.message}`);
    }
    if (findings.length) {
      console.log(`\ncheck-imports: ${findings.length} problem${findings.length === 1 ? "" : "s"} in ${files.length} file${files.length === 1 ? "" : "s"} (${mode}).`);
    }
  }

  if (findings.length) return 1;
  /* A full run that scans nothing is blind, not clean. A run over an explicit list that
   * holds no source files is a list with nothing to check, which is fine. */
  if (!explicit && files.length === 0) {
    if (!json) console.error(`check-imports: scanned no source files under ${path.join(ROOT, "src")}, so this run proves nothing.`);
    return 2;
  }
  return 0;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  process.exit(main(process.argv.slice(2)));
}
