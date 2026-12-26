import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

/**
 * Guard: the front's in-process cache must stay bounded, and by a stated number.
 *
 * Why this exists. On 27 Dec 2026 the front's resident size would not hold still: 81 MB
 * of anonymous memory three minutes after a restart, 113-128 MB at the top of the band
 * twelve minutes later, file-backed pages flat at 54 MB the whole time, so the movement
 * was all heap. The cause was Next's FileSystemCache, which keeps prerendered pages in a
 * process-wide LRU as soon as they are read from disk and defaults to 50 MB of ACCOUNTED
 * size - and the accounting for the largest term is `html.length`, UTF-16 code units,
 * not bytes, so on Telugu pages that "50 MB" is roughly 75-100 MB of real heap. A
 * two-colour flip then has no predictable window: it fits after a restart and stops
 * fitting as the cache fills.
 *
 * The bound is set explicitly in next.config.mjs and this test keeps it that way. It
 * fails on THREE shapes, because a silent regression has three:
 *   1. the key is gone, so nothing bounds the cache but the framework default;
 *   2. the value is not a plain product of integers, so nobody can read what the bound is;
 *   3. the value is at or above the 50 MB default it is supposed to replace, so the
 *      "bound" would restore the exact cap the measurement called too high.
 * A guard that only caught shape 1 would pass a config that set the key to 64 MB.
 */

const here = path.dirname(fileURLToPath(import.meta.url));
const configPath = path.resolve(here, "../next.config.mjs");

/** Next's own default for this key, and the number the 2026-12-27 measurement ruled out. */
const NEXT_DEFAULT_BYTES = 50 * 1024 * 1024;

function readConfig() {
  return fs.readFileSync(configPath, "utf8");
}

/**
 * The config with its comments removed.
 *
 * The bound's own comment quotes Next's 50 MB default verbatim, so a match over the raw
 * file would read the number the comment is explaining rather than the number the config
 * sets - and this guard would then pass a config that set nothing at all.
 */
function readCode() {
  return readConfig()
    .replace(/\/\*[\s\S]*?\*\//g, "")
    .split("\n")
    .filter((line) => !line.trim().startsWith("//"))
    .join("\n");
}

/** The right-hand side of `cacheMaxMemorySize: ...`, or null when the key is absent. */
function boundExpression(source) {
  const match = source.match(/cacheMaxMemorySize\s*:\s*([0-9*\s()]+)/);
  return match ? match[1].trim() : null;
}

/** Evaluate a product of integer literals, the only shape the config may use. */
function evaluateProduct(expression) {
  const factors = expression.split("*").map((factor) => factor.trim());
  let product = 1;
  for (const factor of factors) {
    const value = Number(factor);
    assert.ok(
      Number.isInteger(value) && value > 0,
      `cacheMaxMemorySize uses "${factor}", which is not a positive integer literal. ` +
        "State the bound as a product of integers (8 * 1024 * 1024) so the number it " +
        "produces can be read without running the build.",
    );
    product *= value;
  }
  return product;
}

test("next.config.mjs sets cacheMaxMemorySize explicitly", () => {
  const expression = boundExpression(readCode());
  assert.notEqual(
    expression,
    null,
    "next.config.mjs does not set cacheMaxMemorySize, so the front's page cache falls " +
      "back to Next's 50 MB default. That default is measured in UTF-16 code units for " +
      "the html term, which is roughly 75-100 MB of real heap on Telugu pages and is what " +
      "made the two-colour deploy window depend on uptime. State the bound explicitly.",
  );
});

test("the bound is a product of integer literals", () => {
  const expression = boundExpression(readCode());
  assert.ok(expression !== null, "no cacheMaxMemorySize to read");
  assert.ok(evaluateProduct(expression) > 0);
});

test("the bound is below the framework default it replaces", () => {
  const expression = boundExpression(readCode());
  assert.ok(expression !== null, "no cacheMaxMemorySize to read");
  const bound = evaluateProduct(expression);
  assert.ok(
    bound < NEXT_DEFAULT_BYTES,
    `cacheMaxMemorySize is ${bound} bytes, at or above Next's ${NEXT_DEFAULT_BYTES}-byte ` +
      "default. A bound that restores the default is not a bound: re-derive the " +
      "two-colour window in deploy/host/mv-flip.sh before raising it.",
  );
});
