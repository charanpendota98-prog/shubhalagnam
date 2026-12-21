/**
 * A display name is never shortened to one token.
 *
 * The defect this guards: firstName() returned the first whitespace token, and on a Telugu
 * family-name-first name that token is the surname, so /search/MV1020 was titled "REVULURI" for a
 * member called REVULURI SINDHU ROOPA. Two halves, because either one alone lets it come back:
 * the helper must not exist, and no display site may shorten a name itself.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";

const walk = (dir) => {
  const out = [];
  for (const name of readdirSync(dir)) {
    const p = join(dir, name);
    if (statSync(p).isDirectory()) out.push(...walk(p));
    else if (/\.(ts|tsx)$/.test(p)) out.push(p);
  }
  return out;
};

const sources = walk("src");

test("the token-splitting helper does not exist", () => {
  const names = readFileSync("src/lib/names.ts", "utf8");
  assert.doesNotMatch(names, /export function firstName/, "names.ts must not export firstName again");
});

test("no source file imports or calls firstName", () => {
  // names.ts is where the note about the deleted helper lives, so it is allowed to name it.
  const hits = sources.filter(
    (f) => f !== "src/lib/names.ts" && /\bfirstName\s*\(/.test(readFileSync(f, "utf8")),
  );
  assert.deepEqual(hits, [], `firstName is still called in: ${hits.join(", ")}`);
});

test("the profile hero band shows the whole name", () => {
  const view = readFileSync("src/app/(telugu)/search/[id]/ProfileView.tsx", "utf8");
  const line = view.split("\n").find((l) => l.includes('title={<span className={te ? "telugu" : ""}'));
  assert.ok(line, "the hero band title line was not found; if it moved, move this guard with it");
  assert.match(line, /profile\.full_name/);
  assert.doesNotMatch(line, /split\(|\bparts\[0\]/);
});
