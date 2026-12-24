// A component that nothing imports cannot render, cannot be seen, and cannot be
// fixed by editing it. WhyChooseUs.tsx was edited and then reverted on 2026-12-22
// while chasing a frame that could never exist, because nothing had ever imported
// it. This test is what stops the next one arriving quietly.
//
// The rule: every file under src/components must be imported by something.
// Anything unreferenced is either deleted or listed in EXEMPT with a reason, and
// an exemption that stops being true fails too, so the list cannot rot.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const frontend = path.resolve(here, "..");
const src = path.join(frontend, "src");
const componentsDir = path.join(src, "components");

/** Unreferenced on purpose. Each reason says why the file is still here. */
const EXEMPT = {
  "src/components/CinematicHero.tsx":
    "an earlier search-first hero, superseded by the home hero that ships; kept until the owner decides whether the design returns",
  "src/components/WeddingHeroMotion.tsx":
    "stage 1 of the per-community hero plan, not wired to a route yet; kept as the in-progress design",
};

const EXT = /\.(tsx?|jsx?|mjs)$/;
/* An edge is an import OR a re-export. A barrel (`export { Button } from
   "./Button"`) is what makes a primitive live, and a scanner that only counted
   `import ... from` called all six design-system primitives dead when
   src/components/ui/index.ts was re-exporting them to a page that uses them. */
const SPEC = /(?:import\s+(?:[^'"]*?\sfrom\s+)?|export\s+(?:\*|\{[^}]*\})\s*from\s+|require\(|import\()\s*['"]([^'"]+)['"]/g;

function walk(dir, out = []) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) walk(full, out);
    else if (EXT.test(entry.name)) out.push(full);
  }
  return out;
}

const files = walk(src);

function resolve(spec, fromFile) {
  let base;
  if (spec.startsWith("@/")) base = path.join(src, spec.slice(2));
  else if (spec.startsWith(".")) base = path.resolve(path.dirname(fromFile), spec);
  else return null;
  for (const candidate of [
    base,
    `${base}.tsx`, `${base}.ts`, `${base}.jsx`, `${base}.js`, `${base}.mjs`,
    path.join(base, "index.tsx"), path.join(base, "index.ts"),
  ]) {
    if (fs.existsSync(candidate) && fs.statSync(candidate).isFile()) return path.resolve(candidate);
  }
  return null;
}

const imported = new Set();
for (const file of files) {
  const text = fs.readFileSync(file, "utf8");
  let match;
  SPEC.lastIndex = 0;
  while ((match = SPEC.exec(text))) {
    const target = resolve(match[1], file);
    if (target && target !== path.resolve(file)) imported.add(target);
  }
}

const rel = (file) => path.relative(frontend, file).split(path.sep).join("/");
const componentFiles = files.filter((file) => file.startsWith(componentsDir));
const orphans = componentFiles.filter((file) => !imported.has(file)).map(rel).sort();

test("no component is imported by nothing", () => {
  const unexplained = orphans.filter((file) => !(file in EXEMPT));
  assert.deepEqual(
    unexplained,
    [],
    `these components are imported by nothing, so they can never render:\n  ${unexplained.join("\n  ")}\n` +
      "Delete them, or add them to EXEMPT with the reason they are kept.",
  );
});

test("every exemption is still needed", () => {
  const stale = Object.keys(EXEMPT).filter((file) => !orphans.includes(file));
  assert.deepEqual(
    stale,
    [],
    `these exemptions are stale - the file is now imported, or gone:\n  ${stale.join("\n  ")}`,
  );
});

test("every exemption says why", () => {
  for (const [file, reason] of Object.entries(EXEMPT)) {
    assert.ok(typeof reason === "string" && reason.trim().length > 20, `${file} is exempt with no reason`);
    assert.ok(fs.existsSync(path.join(frontend, file)), `${file} is exempt but does not exist`);
  }
});
