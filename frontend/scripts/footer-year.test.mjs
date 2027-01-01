/**
 * No client component reads the clock during render, and the footer's year comes
 * from the build.
 *
 * WHAT WENT WRONG. SiteFooter is a "use client" component that is also server-rendered
 * and prerendered at build time, and it computed `new Date().getFullYear()` during
 * render. On the day of the build the two agreed; after 31 December the client said
 * 2027 while the served HTML said 2026, so on 1 January 2027 every page on the site
 * threw React error #418 ("text content does not match the server-rendered HTML") and
 * the bytes carried the wrong year for the rest of the year.
 *
 * WHY A GUARD AND NOT JUST A FIX. The fix is three lines and one edit away from being
 * undone by the next person who wants "the current year" in a component. The clock in
 * a client component is only safe inside an effect or an event handler, because those
 * run after hydration; in the render body it is a value the server cannot agree with.
 *
 * The frozen list below is a debt record, not an approval: every entry is a file that
 * reads the clock somewhere, and adding a new one has to be a deliberate edit here.
 * Counted rather than listed by name, because a set cannot tell one read from three.
 */
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const src = path.join(root, "src");
const CLOCK = /new Date\(\)|Date\.now\(\)/g;

/** Every file under src that declares itself a client component. */
function clientFiles(dir = src, acc = []) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) { clientFiles(full, acc); continue; }
    if (!/\.tsx?$/.test(entry.name)) continue;
    const head = fs.readFileSync(full, "utf8").replace(/^\s*(?:\/\/[^\n]*\n|\/\*[\s\S]*?\*\/\s*)*/, "");
    if (/^["']use client["']/.test(head)) acc.push(full);
  }
  return acc;
}

function clockReads(file) {
  return (fs.readFileSync(file, "utf8").match(CLOCK) || []).length;
}

const FROZEN = {
  "src/app/(telugu)/me/page-client.tsx": 3,
  "src/app/(telugu)/me/privacy/page-client.tsx": 1,
  "src/app/(telugu)/referral/referral-client.tsx": 3,
  "src/app/(telugu)/register/page-client.tsx": 3,
  "src/components/CreatorCampaigns.tsx": 1,
  "src/components/LagnaPatrikaStudio.tsx": 1,
  "src/components/PWA.tsx": 2,
  "src/components/ReferralSharePrompt.tsx": 2,
  "src/components/SiteFooter.tsx": 1,
  "src/components/VisitDigest.tsx": 1,
  "src/components/VivahaMuhurthamTeaser.tsx": 1,
  "src/components/WorkerOpsPanel.tsx": 1,
  "src/components/control/Dashboard.tsx": 3,
  "src/components/control/ReferralAdminConsole.tsx": 1,
};

test("the footer's year is passed in, not read during render", () => {
  const file = path.join(src, "components", "SiteFooter.tsx");
  const text = fs.readFileSync(file, "utf8");
  assert.match(
    text,
    /export default function SiteFooter\(\{\s*buildYear\s*\}/,
    "SiteFooter must take the build year as a prop; reading the clock during render is the defect this guards",
  );
  assert.match(text, /useState\(buildYear\)/, "the first render must use the build year, so hydration agrees with the HTML");
  assert.match(
    text,
    /useEffect\(\(\) => \{\s*const current = new Date\(\)\.getFullYear\(\);\s*if \(current !== buildYear\) setYear\(current\);/,
    "an effect must correct the year after hydration when the client has moved past the build",
  );
  const rendered = text.split("\n").find((line) => line.includes("©"));
  assert.ok(rendered, "the footer's © line must exist");
  assert.ok(!CLOCK.test(rendered), "the © line must render {year}, never a clock call");
  // Comments may name it - the fix explains why it is not the answer - so the check
  // looks at code only.
  const code = text.replace(/\/\*[\s\S]*?\*\//g, "").replace(/^\s*\/\/.*$/gm, "");
  assert.ok(!/suppressHydrationWarning/.test(code), "suppressHydrationWarning silences the symptom and leaves the wrong year on the page");
});

test("the shell passes the server's build year to the footer", () => {
  const text = fs.readFileSync(path.join(src, "components", "StaticLocaleShell.tsx"), "utf8");
  assert.match(text, /import \{ BUILD_YEAR \} from "@\/lib\/build-year"/, "the shell must import the build year");
  assert.match(text, /<SiteFooter buildYear=\{BUILD_YEAR\} \/>/, "the footer must be given it; a footer rendered without the prop cannot compile, and one given a clock is the bug again");
});

test("no client component has started reading the clock without this list changing", () => {
  const found = {};
  for (const file of clientFiles()) {
    const n = clockReads(file);
    if (n) found[path.relative(root, file).split(path.sep).join("/")] = n;
  }
  const added = Object.keys(found).filter((f) => !(f in FROZEN));
  const grew = Object.keys(found).filter((f) => f in FROZEN && found[f] > FROZEN[f]);
  assert.deepEqual(
    [...added, ...grew].sort(),
    [],
    "a client component reads the clock somewhere new: " +
      JSON.stringify({ added, grew }) +
      ". That is only safe inside a useEffect or an event handler - those run after hydration. In the render body the server cannot agree with it, and on 1 January every page on the site threw React error #418. Move the read into an effect, or add the file here with a comment saying why its read cannot run during render.",
  );
  const dropped = Object.keys(FROZEN).filter((f) => !(f in found) || found[f] < FROZEN[f]);
  assert.deepEqual(
    dropped.sort(),
    [],
    "these files read the clock fewer times than this list allows: " +
      JSON.stringify(dropped) +
      ". Lower the count in the same commit, so the list stays a record of what exists rather than of what once existed.",
  );
});
