/**
 * The two copy claims Cherry has ruled out must not come back.
 *
 * Cherry's 2026-12-10 voice note: show the plan price and what it gives, never a
 * per-request cost. And we hold no UIDAI or MeitY approval, so no page may
 * promise Aadhaar or PAN verification; we do run photo review, and that is the
 * only review the copy may name.
 *
 * Both were live on 17 December: the pricing cards read "₹99కు 5 రిక్వెస్ట్‌లు"
 * and "₹99 · 5 interest requests", the plans payload carried a per-request unit
 * price, and the Terms promised "Aadhaar/PAN/photo verification". This scans the
 * page sources so a re-added line fails here rather than in a stranger's search
 * result. scripts/check-served-copy.mjs does the same over served bytes after a
 * deploy, which is the half a source scan cannot see: copy that arrives from the
 * plans API at runtime.
 *
 * Scope is page copy: pages, components and lib, plus the two backend modules
 * that build the plans payload. Comments are skipped, because a comment cannot
 * reach a visitor. The safety pages are listed by path and are exempt on purpose:
 * they warn members that a scammer may ask for Aadhaar, which is the opposite of
 * a claim that we verify it.
 */
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const scriptDir = path.dirname(fileURLToPath(import.meta.url));
const frontendRoot = path.resolve(scriptDir, "..");
const repoRoot = path.resolve(frontendRoot, "..");

const RULES = [
  {
    name: "per-request price framing (Telugu)",
    pattern: /₹\s?\d+\s*కు\s*\d+/u,
    why: "a price stated as the rate for N requests; show the plan price and what it gives",
  },
  {
    name: "per-request price framing (English)",
    pattern: /₹\s?\d+\s*(?:→|->|·)\s*\d+\s*(?:interest\s+)?requests?/iu,
    why: "a price stated as the rate for N requests; show the plan price and what it gives",
  },
  {
    name: "per-request cost field",
    pattern: /"per_profile"\s*:/u,
    why: "a per-request unit price in the public payload can be printed by any future page",
  },
  {
    name: "Aadhaar/PAN verification claim",
    pattern: /(?:Aadhaar|ఆధార్)[^<]{0,40}(?:verification|వెరిఫ)/u,
    why: "we hold no UIDAI or MeitY approval; photo review is the only review the copy may name",
  },
];

// Files whose job is to warn members about scammers asking for Aadhaar.
const EXEMPT = new Set([
  "frontend/src/components/ScamGuide.tsx",
  "frontend/src/components/AcceptedNextSteps.tsx",
]);

const SOURCES = [
  "frontend/src/app",
  "frontend/src/components",
  "frontend/src/lib",
  "backend/interest.py",
  "backend/main.py",
];

function collect(target) {
  const full = path.join(repoRoot, target);
  if (fs.statSync(full).isFile()) return [target];
  const out = [];
  for (const entry of fs.readdirSync(full, { withFileTypes: true })) {
    const rel = path.posix.join(target, entry.name);
    if (entry.isDirectory()) out.push(...collect(rel));
    else if (/\.(ts|tsx|mjs|py)$/.test(entry.name)) out.push(rel);
  }
  return out;
}

const isComment = (line) => /^\s*(\/\/|\/\*|\*|#)/.test(line);

test("no page copy offers the plans as a per-request rate or claims Aadhaar verification", () => {
  const files = SOURCES.flatMap(collect).filter((rel) => !EXEMPT.has(rel));
  assert.ok(files.length > 100, `expected the page sources, scanned only ${files.length} files`);
  const failures = [];
  for (const rel of files) {
    const lines = fs.readFileSync(path.join(repoRoot, rel), "utf8").split("\n");
    lines.forEach((line, index) => {
      if (isComment(line)) return;
      for (const rule of RULES) {
        if (rule.pattern.test(line)) {
          failures.push(`${rel}:${index + 1} ${rule.name} — ${line.trim().slice(0, 140)}`);
        }
      }
    });
  }
  assert.deepEqual(failures, [], `${failures.length} forbidden copy claim(s) in page sources`);
});

test("the exempt safety pages are still only warnings, not claims", () => {
  for (const rel of EXEMPT) {
    const text = fs.readFileSync(path.join(repoRoot, rel), "utf8");
    // They must keep warning about Aadhaar, and must not say we verify it.
    assert.ok(/Aadhaar|ఆధార్/.test(text), `${rel} no longer mentions Aadhaar; if the warning moved, move the exemption with it`);
    assert.ok(!/we verify Aadhaar|Aadhaar verification|ఆధార్ వెరిఫికేషన్/i.test(text), `${rel} now makes a verification claim`);
  }
});
