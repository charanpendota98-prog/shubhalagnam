// A registration form this long is exactly where autofill and password managers
// earn their keep, and a control without a name attribute is a field the browser
// cannot fill. Confirmed on live before this: 18 rendered fields, 32 controls in
// source, ZERO name attributes. Labels and aria-labels were there, so the form was
// operable and readable - what was broken was autofill.
//
// This pins a name on every control in the file, and pins that the two field
// components derive one so a new field cannot arrive unnamed.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = new URL("..", import.meta.url).pathname;
const src = fs.readFileSync(path.join(root, "src/app/(telugu)/register/page-client.tsx"), "utf8");
const lines = src.split("\n");

test("every control in the registration form carries a name", () => {
  const missing = [];
  lines.forEach((line, i) => {
    if (!/^\s*<(input|select|textarea)\b/.test(line)) return;
    const window = lines.slice(i, i + 4).join("\n");
    if (!/name=(\{|")/.test(window)) missing.push(`${i + 1}: ${line.trim().slice(0, 60)}`);
  });
  assert.deepEqual(missing, [], "controls without a name attribute:\n" + missing.join("\n"));
});

test("the two field components derive a name for every field they render", () => {
  assert.match(src, /const controlName =/, "the field components must derive a control name");
  assert.equal((src.match(/name=\{controlName\}/g) || []).length, 2, "both SelectField and TextField must send it");
});

test("no two controls share a name", () => {
  const names = [];
  lines.forEach((line, i) => {
    if (!/^\s*<(input|select|textarea)\b/.test(line)) return;
    const window = lines.slice(i, i + 4).join("\n");
    const m = /name="([^"]+)"/.exec(window);
    if (m) names.push(m[1]);
  });
  const dupes = names.filter((n, i) => names.indexOf(n) !== i);
  assert.deepEqual([...new Set(dupes)], [], "duplicate control names would make autofill ambiguous");
  assert.ok(names.length >= 30, `expected at least 30 explicitly named controls, found ${names.length}`);
});
