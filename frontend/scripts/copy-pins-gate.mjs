#!/usr/bin/env node
/**
 * Run the copy-string sweep as a gate, against the base the change is actually measured
 * against - and fail when no base can be resolved rather than reporting clean.
 *
 * The policy:
 *   - on a pull request, the merge base with origin/$GITHUB_BASE_REF, so a branch that is
 *     behind main does not report every string main changed since it forked;
 *   - on a push to main, HEAD^, because the unit of change there is the commit that landed;
 *   - locally, the merge base with origin/main if that ref exists, else HEAD^;
 *   - if none of those resolve, fail with the reason. A gate that compared nothing is not
 *     a pass, and this is the whole reason the sweep exists.
 *
 *
 * KNOWN LIMITATION, and it is why this is not wired into test:static yet: the CI checkout
 * is shallow (fetch-depth 1), so neither origin/<base> nor the history behind it is present.
 * The gate fetches the ref, then unshallows, and if the merge base still will not resolve it
 * fails rather than passing. On the current workflow it fails like this:
 *
 *   copy-pins: FAILED, no base could be resolved and nothing was compared
 *   (merge base with origin/main did not resolve, even after fetching it)
 *
 * Wiring it needs fetch-depth on the job (or an unshallow before the step), and then a real
 * pull request that removes a pinned string must be seen to go red before anyone trusts it.
 * It runs the sweep from the repository root because the sweep's pathspecs are repo-relative,
 * and it prints the sweep's own line so the run's log shows what it examined.
 */
import { spawnSync } from "node:child_process";
import path from "node:path";

function git(cwd, ...args) {
  const run = spawnSync("git", args, { cwd, encoding: "utf8" });
  return { ok: run.status === 0, out: (run.stdout || "").trim(), err: (run.stderr || "").trim() };
}

export function resolveBase(cwd, env = process.env) {
  const tried = [];
  const tryRev = (label, rev) => {
    const r = git(cwd, "rev-parse", "--verify", "--quiet", rev);
    if (r.ok && r.out) return r.out;
    tried.push(`${label} (${rev}) did not resolve`);
    return null;
  };

  const baseRef = (env.GITHUB_BASE_REF || "").trim();
  if (baseRef) {
    let mergeBase = git(cwd, "merge-base", `origin/${baseRef}`, "HEAD");
    if (!(mergeBase.ok && mergeBase.out)) {
      // A shallow CI checkout has neither the base ref nor the history behind it. Fetch the
      // ref first; if the merge base still will not resolve, deepen to the full history, because
      // a depth-limited fetch stops short of the point where the branches meet.
      const refFetch = git(cwd, "fetch", "--no-tags", "--quiet", "origin",
          `+refs/heads/${baseRef}:refs/remotes/origin/${baseRef}`);
      mergeBase = git(cwd, "merge-base", `origin/${baseRef}`, "HEAD");
      if (!(mergeBase.ok && mergeBase.out)) {
        const deep = git(cwd, "fetch", "--no-tags", "--quiet", "--unshallow", "origin");
        mergeBase = git(cwd, "merge-base", `origin/${baseRef}`, "HEAD");
        if (!(mergeBase.ok && mergeBase.out)) {
          const why = (deep.err || refFetch.err || "git said nothing").split("\n")[0];
          tried.push(`merge base with origin/${baseRef} did not resolve even after fetching the ref and unshallowing (${why})`);
        }
      }
    }
    if (mergeBase.ok && mergeBase.out) return { base: mergeBase.out, why: `merge base with origin/${baseRef}` };
    else if (!tried.length) tried.push(`merge base with origin/${baseRef} did not resolve`);
  } else if ((env.GITHUB_EVENT_NAME || "") === "push") {
    const parent = tryRev("HEAD^", "HEAD^");
    if (parent) return { base: parent, why: "HEAD^ on a push to main" };
  } else {
    const mergeBase = git(cwd, "merge-base", "origin/main", "HEAD");
    if (mergeBase.ok && mergeBase.out) return { base: mergeBase.out, why: "merge base with origin/main" };
    tried.push("merge base with origin/main did not resolve");
    const parent = tryRev("HEAD^", "HEAD^");
    if (parent) return { base: parent, why: "HEAD^ locally" };
  }
  return { base: null, why: tried.join("; ") || "no base ref, no event name, no parent" };
}

export function run(cwd, env = process.env) {
  const root = git(cwd, "rev-parse", "--show-toplevel");
  if (!root.ok) return { status: 2, output: "copy-pins: not a git repository, so nothing was compared" };
  const { base, why } = resolveBase(root.out, env);
  if (!base) {
    return {
      status: 2,
      output: `copy-pins: FAILED, no base could be resolved and nothing was compared (${why})`,
    };
  }
  const script = path.join(root.out, "scripts", "copy-string-sweep.py");
  const sweep = spawnSync("python3", [script, "--base", base, "--require-base"], {
    cwd: root.out,
    encoding: "utf8",
  });
  const output = `${sweep.stdout || ""}${sweep.stderr || ""}`.trim();
  return { status: sweep.status === 0 ? 0 : 1, output: `${output}\ncopy-pins: base ${base.slice(0, 12)} (${why})` };
}

if (process.argv[1] && process.argv[1].endsWith("copy-pins-gate.mjs")) {
  const result = run(process.cwd());
  console.log(result.output);
  process.exit(result.status);
}
