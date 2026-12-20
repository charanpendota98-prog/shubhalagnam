/**
 * The alt text and the creation record must say the same thing.
 *
 * Every decorative still has `public/editorial/scenes/<key>.provenance.json`, whose `subject`
 * says what the frame shows. The alt text in `src/lib/wedding-scenes.ts` is what a screen-reader
 * user is told. Twice now a scene was regenerated and the alt text kept describing the picture
 * that had been replaced - a visitor on six pages was told about brass tumblers while the image
 * was a venue at dusk. This test fails the moment the two drift apart again, and its message says
 * which line to change.
 */
import assert from "node:assert/strict";
import test from "node:test";
import { readFileSync, readdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const registry = readFileSync(join(here, "../src/lib/wedding-scenes.ts"), "utf8");
const sceneDir = join(here, "../public/editorial/scenes");

function record(key) {
  return JSON.parse(readFileSync(join(sceneDir, `${key}.provenance.json`), "utf8"));
}

function registryBlocks() {
  const blocks = new Map();
  const re = /\n  "([a-z0-9-]+)": \{\n([\s\S]*?)\n  \},/g;
  let m;
  while ((m = re.exec(registry))) blocks.set(m[1], m[2]);
  return blocks;
}

test("every scene's English alt is the subject its creation record names", () => {
  const blocks = registryBlocks();
  assert.ok(blocks.size >= 25, `expected the full scene registry, parsed ${blocks.size}`);
  const problems = [];
  for (const [key, body] of blocks) {
    const alt = /alt: \{\s*\n\s*en: "([^"]*)"/.exec(body);
    if (!alt) { problems.push(`${key}: no English alt`); continue; }
    let subject;
    try { subject = String(record(key).subject || "").trim(); }
    catch { problems.push(`${key}: no creation record beside it`); continue; }
    if (alt[1] !== subject) {
      problems.push(`${key}: alt says "${alt[1]}" but the record says "${subject}"`);
    }
  }
  assert.deepEqual(problems, [], `alt text and creation record disagree:\n  ${problems.join("\n  ")}`);
});

test("every scene has a Telugu alt in Telugu script", () => {
  const blocks = registryBlocks();
  const problems = [];
  for (const [key, body] of blocks) {
    const te = /alt: \{[\s\S]*?\n\s*te: "([^"]*)"/.exec(body);
    if (!te || !/[\u0C00-\u0C7F]/.test(te[1])) problems.push(key);
  }
  assert.deepEqual(problems, [], `scenes with a missing or non-Telugu alt: ${problems.join(", ")}`);
});

test("the faith in the registry and the faith in the creation record agree", () => {
  const blocks = registryBlocks();
  const problems = [];
  for (const [key, body] of blocks) {
    const f = /faith: "(\w+)"/.exec(body);
    if (!f) { problems.push(`${key}: no faith`); continue; }
    let rec;
    try { rec = record(key); } catch { continue; }
    if (rec.faith && rec.faith !== f[1]) problems.push(`${key}: registry ${f[1]} vs record ${rec.faith}`);
  }
  assert.deepEqual(problems, [], `faith disagrees:\n  ${problems.join("\n  ")}`);
});
