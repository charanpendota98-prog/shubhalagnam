import test from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { parseFindings, scanSource, spliceFindings } from "./check-imports.mjs";

const HERE = fileURLToPath(new URL(".", import.meta.url));
const FIXTURES = path.join(HERE, "fixtures", "check-imports");
const fixture = (name) => fs.readFileSync(path.join(FIXTURES, name), "utf8");
const cli = (...args) =>
  spawnSync(process.execPath, [path.join(HERE, "check-imports.mjs"), ...args], { encoding: "utf8" });

/* Which mode this machine can run. The compiler is a devDependency, so CI has it; a hand
 * run without npm install gets the narrow rule and the guard says so. The tests assert
 * what each mode must catch rather than pretending the two are the same. */
const hasCompiler = parseFindings("const a = 1;", "probe.ts") !== null;

test("the register splice is caught, on the line that was spliced", () => {
  const findings = scanSource(fixture("register-splice.tsx"), "register-splice.tsx");
  assert.equal(findings.length >= 1, true, "the spliced import must be reported");
  assert.equal(findings[0].line, 5, "the finding points at the line the import was spliced onto");
  assert.match(findings[0].message, /does not parse|top level/);
});

test("the same file with the import above the block is clean", () => {
  assert.deepEqual(scanSource(fixture("clean-multiline-import.tsx"), "clean.tsx"), []);
});

test("an import inside a function body is caught where the compiler is available", () => {
  const findings = scanSource(fixture("import-in-function.ts"), "import-in-function.ts");
  if (!hasCompiler) {
    /* The no-compiler rule is narrower on purpose and this is the shape it does not see:
     * the block was opened by a function, not by an import. Recorded rather than hidden. */
    assert.deepEqual(findings, [], "splice-only mode does not claim to catch a function body");
    return;
  }
  assert.equal(findings.length, 1, "an import a level down from the file must be reported");
  assert.equal(findings[0].line, 4);
  assert.match(findings[0].message, /top level/);
});

test("a dynamic import and import.meta are not findings, at any depth", () => {
  assert.deepEqual(scanSource(fixture("dynamic-import-in-function.ts"), "dynamic.ts"), []);
});

test("the word import in JSX text, and an apostrophe in it, are not findings", () => {
  assert.deepEqual(scanSource(fixture("jsx-text-mentions-import.tsx"), "jsx.tsx"), []);
});

test("a splice-shaped line inside a template literal is not a finding", () => {
  assert.deepEqual(scanSource(fixture("template-mentions-import.ts"), "template.ts"), []);
});

test("the no-compiler rule catches the register shape on its own", () => {
  const findings = spliceFindings(fixture("register-splice.tsx"), "register-splice.tsx");
  assert.equal(findings.length, 1);
  assert.equal(findings[0].line, 5);
  assert.match(findings[0].message, /named import or export block/);
});

test("the no-compiler rule does not flag a top-level import after a component", () => {
  /* The shape that made the first, brace-counting version of this guard report three
   * false findings on this repo's own src: an import at the top level, after the
   * component that uses it. It is legal, and it must stay legal. */
  const text = 'export function Panel() {\n  return <p>{"ok"}</p>;\n}\n\nimport LocaleAnchor from "@/components/LocaleAnchor";\n';
  assert.deepEqual(spliceFindings(text, "panel.tsx"), []);
});

test("this repo's src parses clean, over a real number of files", () => {
  const result = cli("--json", "src");
  assert.equal(result.status, 0, `check-imports reported findings on src:\n${result.stdout}${result.stderr}`);
  const parsed = JSON.parse(result.stdout);
  assert.deepEqual(parsed.findings, []);
  assert.equal(parsed.scanned > 300, true, `only ${parsed.scanned} files scanned, so this run proves little`);
});

test("the CLI exit codes are the contract: 1 findings, 0 clean, 3 a path that is not there", () => {
  const red = cli(path.join(FIXTURES, "register-splice.tsx"));
  assert.equal(red.status, 1, "a finding exits 1");
  assert.match(red.stdout, /register-splice\.tsx:5:/, "the report names the file and the line");

  const green = cli(path.join(FIXTURES, "clean-multiline-import.tsx"));
  assert.equal(green.status, 0, "a clean file exits 0");

  const missing = cli("no/such/file.ts");
  assert.equal(missing.status, 3, "a path that does not exist is a usage error, not a pass");
});
