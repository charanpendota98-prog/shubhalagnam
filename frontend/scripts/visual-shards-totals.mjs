#!/usr/bin/env node
/**
 * Recompute the per-shard totals in tests/visual-shards.json from the per-file seconds.
 *
 * WHY THIS EXISTS. `declared_seconds` and `total_seconds` are copies of numbers `file_seconds`
 * already holds: a shard's declared total is the sum of its bucket, and the file total is the sum
 * of every entry. Both were maintained by hand, so adding one spec meant doing arithmetic in a
 * deep JSON file, and the only thing standing between a hand-written total and the truth was a
 * guard whose tolerance absorbed the difference. That tolerance is now exact, and this is the
 * command that satisfies it: adding a spec is `--write`, not a sum in your head.
 *
 *   node scripts/visual-shards-totals.mjs          # report drift, exit 1 if any
 *   node scripts/visual-shards-totals.mjs --write  # rewrite the totals from the buckets
 */
import {readFileSync, writeFileSync} from "node:fs";
import path from "node:path";
import {fileURLToPath} from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const MANIFEST = path.join(HERE, "..", "tests", "visual-shards.json");
const round = (value) => Math.round(value * 10) / 10;

export function recompute(manifest) {
  const seconds = manifest.file_seconds ?? {};
  const declared = {};
  for (const [shard, files] of Object.entries(manifest.buckets ?? {})) {
    declared[shard] = round(files.reduce((total, file) => total + (seconds[file] ?? 0), 0));
  }
  const total = round(Object.values(seconds).reduce((sum, value) => sum + value, 0));
  return {declared, total};
}

/**
 * Replace one TOP-LEVEL number in the manifest text, and nothing else.
 *
 * WHY NOT A REGEX. The file holds two keys called total_seconds: the root one, which is the
 * manifest's own sum, and `measured.total_seconds`, which records which run the per-file
 * durations came from. They are different quantities with the same name, and the first version
 * of this command replaced the first match in the file - so it rewrote the provenance field and
 * left the number it was written to fix, while printing that it had succeeded. Matching the last
 * occurrence would fix today's file and break the moment anyone adds another one below the root.
 *
 * So this walks the text, tracks brace depth outside strings, and only acts on a key that is a
 * direct member of the root object. `measured` is at depth 2 and cannot be reached, which makes
 * "never write the provenance subtree" true by construction rather than by a careful pattern.
 */
export function replaceTopLevelNumber(raw, key, value) {
  const target = `"${key}":`;
  let depth = 0;
  let inString = false;
  let escaped = false;
  for (let i = 0; i < raw.length; i += 1) {
    const ch = raw[i];
    if (inString) {
      if (escaped) escaped = false;
      else if (ch === "\\") escaped = true;
      else if (ch === '"') inString = false;
      continue;
    }
    if (ch === '"') {
      if (depth === 1 && raw.startsWith(target, i)) {
        const afterKey = i + target.length;
        const number = /^\s*(-?[0-9.]+)/.exec(raw.slice(afterKey));
        if (!number) return raw;
        return raw.slice(0, afterKey) + " " + value + raw.slice(afterKey + number[0].length);
      }
      inString = true;
      continue;
    }
    if (ch === "{") depth += 1;
    else if (ch === "}") depth -= 1;
  }
  return raw;
}

/** The text this command would write, given the raw file and the recomputed numbers. */
export function writeTotals(raw, {declared, total}) {
  const block = `"declared_seconds": {\n${Object.entries(declared)
    .map(([shard, value]) => `  "${shard}": ${value.toFixed(1)}`)
    .join(",\n")}\n }`;
  const withDeclared = raw.replace(/"declared_seconds": \{[^}]*\}/, block);
  return replaceTopLevelNumber(withDeclared, "total_seconds", total.toFixed(1));
}

export function drift(manifest) {
  const {declared, total} = recompute(manifest);
  const out = [];
  for (const [shard, value] of Object.entries(declared)) {
    const current = manifest.declared_seconds?.[shard];
    if (current === undefined || Math.abs(current - value) > 1e-9) out.push({shard, declared: current, computed: value});
  }
  if (typeof manifest.total_seconds === "number" && Math.abs(manifest.total_seconds - total) > 1e-9) {
    out.push({shard: "total_seconds", declared: manifest.total_seconds, computed: total});
  }
  return {out, declared, total};
}

const isMain = process.argv[1] && path.resolve(process.argv[1]) === path.resolve(fileURLToPath(import.meta.url));
if (isMain) {
  const manifest = JSON.parse(readFileSync(MANIFEST, "utf8"));
  const {out, declared, total} = drift(manifest);
  if (process.argv.includes("--write")) {
    // Rewrite the numbers in place rather than re-serialising the file: JSON.stringify turns
    // 5.0 into 5 and would touch thirty lines that have nothing to do with this change. The
    // file's own style is one-space indent and one decimal place, so the replacement matches it.
    const raw = readFileSync(MANIFEST, "utf8");
    const next = writeTotals(raw, {declared, total});
    writeFileSync(MANIFEST, next);
    console.log(`rewrote ${Object.keys(declared).length} shard totals and total_seconds (${total}s)`);
  } else if (out.length) {
    for (const row of out) console.error(`${row.shard}: declared ${row.declared}, files sum to ${row.computed}`);
    console.error("run with --write to recompute them from the buckets");
    process.exit(1);
  } else {
    console.log(`totals agree with the buckets: ${Object.keys(declared).length} shards, ${total}s`);
  }
}
