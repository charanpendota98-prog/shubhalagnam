import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

/**
 * Guard: a production build must typecheck.
 *
 * On 16 Dec 2026 a shared clone carried an uncommitted change setting
 * `typescript.ignoreBuildErrors` to true so a local build would not repeat the
 * typecheck. A front was built from that clone and deployed as build
 * WBydGfA1RqwlqyhEyODuJ (release 5cfd0730). That time it cost nothing, because
 * CI had typechecked the same tree half an hour earlier, but the only thing
 * standing between the practice and a type-broken deploy was that coincidence.
 *
 * This guard makes the setting a fact the gate checks rather than a habit:
 * a committed `true` cannot merge, and a local `true` cannot ship through the
 * gate's own build either.
 *
 * It fails on THREE shapes, because the defect has three:
 *   1. the typescript block is gone, so nothing declares the intent;
 *   2. ignoreBuildErrors is missing, so the intent is unstated;
 *   3. ignoreBuildErrors is true, so the intent is the wrong one.
 * A guard that only catches shape 3 would pass a config that stopped declaring
 * the flag at all, which is the same defect wearing a different shape.
 */

const here = path.dirname(fileURLToPath(import.meta.url));
const configPath = path.resolve(here, "../next.config.mjs");

function readConfig() {
  return fs.readFileSync(configPath, "utf8");
}

function typescriptBlock(source) {
  const match = source.match(/typescript\s*:\s*\{([^}]*)\}/);
  return match ? match[1] : null;
}

test("next.config.mjs declares a typescript block", () => {
  const source = readConfig();
  const block = typescriptBlock(source);
  assert.notEqual(
    block,
    null,
    "next.config.mjs has no `typescript: { ... }` block. A build config that stops " +
      "declaring the typescript settings is a config that stopped stating whether a " +
      "production build typechecks; state it explicitly as { ignoreBuildErrors: false }.",
  );
});

test("typescript.ignoreBuildErrors is stated, not left to the default", () => {
  const block = typescriptBlock(readConfig());
  assert.ok(block !== null, "no typescript block to read");
  const match = block.match(/ignoreBuildErrors\s*:\s*(true|false)\b/);
  assert.notEqual(
    match,
    null,
    "the typescript block does not set ignoreBuildErrors. Next's default can change and a " +
      "missing key reads as permission; state `ignoreBuildErrors: false` so the intent is in the file.",
  );
});

test("typescript.ignoreBuildErrors is false, so a production build typechecks", () => {
  const block = typescriptBlock(readConfig());
  assert.ok(block !== null, "no typescript block to read");
  const match = block.match(/ignoreBuildErrors\s*:\s*(true|false)\b/);
  assert.ok(match !== null, "ignoreBuildErrors is not stated");
  assert.equal(
    match[1],
    "false",
    "typescript.ignoreBuildErrors is true, so a production build would ship type errors " +
      "instead of failing. It was set to true on 16 Dec 2026 to skip a local typecheck in a " +
      "shared clone, and a front built that way was deployed. Never commit it.",
  );
});
