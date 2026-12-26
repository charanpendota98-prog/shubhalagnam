#!/usr/bin/env node
/**
 * A path one branch CREATES must not be created by another branch that is still open.
 *
 * WHY THIS EXISTS
 * Two same-path collisions in one day, both caught by a tool refusing rather than by a
 * review: docs/telugu-term-decisions.json (one term against seven) and
 * frontend/tests/fixed-element-text-cover.spec.ts (257 lines against 571). Whichever of
 * those merged second would have silently replaced the first one's file, and a green gate
 * would have licensed it. LESSONS 23 and 25 record the rule and both are marked
 * "Convention (not CI-enforced)", which means neither catches itself.
 *
 * WHAT IT CHECKS
 * The paths this branch has that the base does NOT have today (status A in a two-dot
 * comparison), intersected with the same question asked of every other open branch. A path
 * both branches create cannot be merged twice: the second merge overwrites the first file
 * rather than conflicting, so git reports success and the gate has nothing to complain about.
 *
 * WHY TWO DOTS AND NOT THREE
 * Three dots asks what was added since the merge base, which is a fact about history: it
 * needs the merge base to exist in the clone, and it calls a path "added by the branch" even
 * when main has since added it independently, which is a collision that is not one. Two dots
 * asks what the branch has that the base lacks today, which is the question this gate is
 * actually asking. It also needs no history beyond the two commits, so a shallow clone and a
 * branch whose merge base predates the clone depth are both fine - which matters because
 * this step reads every open pull request's branch and one stale pull request took the whole
 * queue down on 2026-12-25 with "no merge base".
 *
 * IT IS DELIBERATELY NOT A DIFF. A diff would flag every ordinary edit two branches make to
 * the same file, which is normal and resolvable. This is about CREATION only: a file that
 * does not exist on the base and is being added twice.
 *
 * USAGE
 *   node scripts/created-path-collision.mjs --base origin/main --head HEAD \
 *        --other branchA branchB ...            (branches already fetched locally)
 *   node scripts/created-path-collision.mjs --base origin/main --head HEAD \
 *        --other-json others.json               ({ "branch": ["path", ...], ... })
 *
 * EXIT
 *   0 no collision, 1 collision (named), 2 usage or git failure. It never exits 0 on an
 *   error: a check that cannot run must not read as a check that passed.
 */
import { execFileSync } from "node:child_process";

function arg(name, fallback = null) {
  const i = process.argv.indexOf(`--${name}`);
  if (i === -1) return fallback;
  const out = [];
  for (let j = i + 1; j < process.argv.length && !process.argv[j].startsWith("--"); j += 1) out.push(process.argv[j]);
  return out.length ? out : fallback;
}

function git(args) {
  return execFileSync("git", args, { encoding: "utf8" });
}

function createdPaths(base, ref) {
  // Two dots, deliberately: the question is what this ref has that the base lacks today,
  // not what was added since a merge base that a shallow clone may not even contain.
  const out = git(["diff", "--name-status", "--diff-filter=A", base, ref]);
  return out
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line) => line.split("\t").slice(1).join("\t"))
    .filter(Boolean);
}

function main() {
  const base = arg("base", ["origin/main"])[0];
  const head = arg("head", ["HEAD"])[0];
  const otherBranches = arg("other", []);
  const otherJson = arg("other-json", null);

  let mine;
  try {
    mine = createdPaths(base, head);
  } catch (err) {
    console.error(`created-path-collision: cannot diff ${base}..${head}: ${err.message}`);
    process.exit(2);
  }

  const others = {};
  if (otherJson) {
    const fs = require("node:fs");
    Object.assign(others, JSON.parse(fs.readFileSync(otherJson[0], "utf8")));
  }
  for (const branch of otherBranches) {
    try {
      others[branch] = createdPaths(base, branch);
    } catch (err) {
      console.error(`created-path-collision: cannot read ${branch}: ${err.message}`);
      process.exit(2);
    }
  }

  const mineSet = new Set(mine);
  const collisions = [];
  for (const [branch, paths] of Object.entries(others)) {
    for (const p of paths) {
      if (mineSet.has(p)) collisions.push({ path: p, branch });
    }
  }

  const examined = Object.keys(others);
  const shown = examined.length <= 20 ? examined.join(", ") : `${examined.slice(0, 20).join(", ")} and ${examined.length - 20} more`;
  console.log(
    `created-path-collision: this branch creates ${mine.length} path(s); compared against ${examined.length} other branch(es): ${shown || "(none)"}`,
  );
  if (collisions.length === 0) {
    console.log("no path is created by two branches");
    return 0;
  }
  console.log(`::error title=Created path collision::${collisions.length} path(s) are created by more than one branch`);
  for (const c of collisions) {
    console.log(`  ${c.path}  <- also created by ${c.branch}`);
  }
  console.log(
    "A path two branches create cannot be merged twice: the second merge overwrites the file rather than conflicting, and git reports success.",
  );
  return 1;
}

process.exit(main());
