/**
 * Interpreter sites: what a shell guard actually runs.
 *
 * gate-parity.mjs asks one question about a shell guard: does it run another guard, so that the
 * guard under it is covered by a gate. It answered that question by looking for the guard's file
 * name immediately after an interpreter (`bash path/name.sh`). A call through a variable
 * (`bash "$SCRIPT"`, with SCRIPT set three lines above) is the same execution and was invisible,
 * so a guard that ran its subject through a variable was reported as executed by no gate. The only
 * way past that report was to rewrite the call as a literal, which is what
 * deploy/host/test-mv-flip-sameport.sh does today: a comment there says the literal exists to make
 * this scan see it. A scan that changes the code it reads is not measuring the code.
 *
 * So this module reads the site instead. Every interpreter call in a shell guard is classified into
 * exactly one of four outcomes, and only the third is a failure:
 *
 *   seen         the target resolves to a path in this repository. It is coverage, and the path is
 *                named. Resolution follows a variable to its assignment in the same file, including
 *                a path built from the file's own directory (HERE="$(cd "$(dirname ...)" && pwd)"),
 *                and a literal name after a variable ("$HERE"/name.sh).
 *   allowed      the target is dynamic and a RULE below holds for this call, with its conditions
 *                checked here rather than assumed. The rule's own words are printed next to the
 *                site, because a rule that is true when written can quietly stop being true.
 *   not-proven   the target is dynamic and no rule holds. This fails the gate and names the file and
 *                line. There is no flag and no skip: the way past it is a rule that states a class of
 *                call and checks its conditions, or a change to the call.
 *   out-of-scope the target cannot be a file in this repository - a temp file, an absolute box path,
 *                a value built at runtime. Such a site cannot carry coverage either way, so it is
 *                counted and skipped rather than guessed at.
 *
 * A variable is not followed when its assignment reads the environment (`VAR="${VAR:-...}"` or a
 * `[ -z "${VAR:-}" ]` guard) or when it is a function's positional parameter. Those are the two
 * dynamic shapes in the repository, and both are decided by a rule, not by a guess: resolving an
 * env-overridable variable to its default would report a path the run may never execute.
 *
 * What this does NOT see, stated rather than implied: a bare command through a variable
 * ("$GUARD" arg), because there is no interpreter to anchor on; and a JS or Python guard building a
 * path in a string, which gate-parity covers with its own looser mention test.
 */

import path from "node:path";

const SCRIPT_EXT = /\.(sh|bash|mjs|js|cjs|py)$/;
const INTERPRETERS = ["bash", "sh", "zsh", "source", "exec", "node", "python", "python3"];
const INTERP_RE = new RegExp(
  String.raw`(?:^|[;&|(\x60]|\$\(|\bthen\b|\bdo\b|\belse\b)\s*(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)*(${INTERPRETERS.join("|")})\s+((?:"[^"]*"|'[^']*'|[^\s"'])+)`,
  "g",
);
const ASSIGN_RE = /^\s*(?:export\s+|local\s+|readonly\s+|declare\s+)?([A-Za-z_][A-Za-z0-9_]*)=(.*)$/;
const FUNC_RE = /^\s*(?:function\s+([A-Za-z_][A-Za-z0-9_-]*)|([A-Za-z_][A-Za-z0-9_-]*)\s*\(\s*\))/;

const posix = path.posix;

const SELF_DIR_TOKEN = "\u0000selfdir\u0000";
const REPO_ROOT = "\u0000repo-root\u0000";
/** The directory a `VAR="$(cd "$(dirname "$0")...)" && pwd)"` line names, relative to the file. */
function directoryValue(line) {
  // Strip the wrapper, not the quotes one at a time: the value nests quotes
  // ("$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"), so a quote-by-quote read mangles it.
  const text = line
    .replace(/\$\(\s*dirname\s+"[^"]*"\s*\)/g, "")
    .replace(/\$\(\s*dirname\s+'[^']*'\s*\)/g, "")
    .replace(/\$\(\s*dirname\s+[^\s)]+\s*\)/g, "")
    .replace(/\$\(\s*cd\s*/g, "")
    .replace(/&&\s*pwd\s*\)/g, "");
  const tail = text.slice(text.indexOf("=") + 1).replace(/["']/g, "").trim();
  return tail ? posix.normalize(tail) : ".";
}

const stripQuotes = (text) => text.replace(/["']/g, "");
const lineOf = (lines, index) => index + 1;

/** The assignments in a file, in order, with the line each one sits on. */
function readAssignments(lines) {
  const assigns = new Map();
  const selfDir = new Map();
  for (let i = 0; i < lines.length; i++) {
    if (/^\s*\[/.test(lines[i])) continue; // a test, not an assignment
    // Every NAME=value pair on the line: "local script="$1" root="$2"" assigns both.
    for (const pair of lines[i].matchAll(/(?:^|\s)([A-Za-z_][A-Za-z0-9_]*)=("[^"]*"|'[^']*'|\S+)/g)) {
      const name = pair[1];
      const value = pair[2].trim();
      if (!value || value.startsWith("(")) continue; // an array
      if (!assigns.has(name)) assigns.set(name, []);
      assigns.get(name).push({ line: lineOf(lines, i), value });
      // A directory variable is the value the file computes, which is the script's own directory
      // only when the expression stops there: ROOT="$(cd "$(dirname "$0")/../.." && pwd)" is the
      // repository root, and substituting the script's directory for it would invent a path.
      if (/dirname/.test(lines[i]) && /BASH_SOURCE|\$0/.test(lines[i])) {
        selfDir.set(name, directoryValue(lines[i]));
      } else if (/git\s+rev-parse\s+--show-toplevel/.test(lines[i])) {
        // The repository root, spelled by asking git rather than by counting ".." from the file.
        selfDir.set(name, REPO_ROOT);
      }
    }
  }
  return { assigns, selfDir };
}

/** The function a line sits inside, if any: the nearest definition above it. */
function enclosingFunction(lines, line) {
  for (let i = Math.min(line, lines.length) - 1; i >= 0; i--) {
    const match = lines[i].match(FUNC_RE);
    if (match) return match[1] ?? match[2];
  }
  return null;
}

function readEnvironment(lines, name) {
  const selfReference = new RegExp(String.raw`^\$\{${name}[:-]`);
  const emptinessTest = new RegExp(String.raw`\[\s*-z\s+"?\$\{?${name}\b`);
  for (const line of lines) {
    const assign = line.match(ASSIGN_RE);
    if (assign && assign[1] === name && selfReference.test(assign[2].trim().replace(/^["']/, ""))) return true;
    if (emptinessTest.test(line)) return true;
  }
  return false;
}

/**
 * Calls of `fn` in this file, with their arguments. The definition line is not a call.
 */
function callsOf(lines, fn) {
  const out = [];
  // A call can follow a command separator, an opening brace (a one-line function body), a
  // substitution, or one of the shell's block keywords.
  const call = new RegExp(String.raw`(?:^|[;&|(\x60{]|\$\(|\bthen\b|\bdo\b|\belse\b)\s*${fn}\s+(.+)$`);
  for (let i = 0; i < lines.length; i++) {
    // A one-line function body defines AND calls: "case_one() { run_it --script "$1"; }" is a
    // definition and the only call site of run_it. Skipping the line would lose the call.
    const line = FUNC_RE.test(lines[i]) ? lines[i].replace(/^[^{]*\{/, "") : lines[i];
    const match = line.match(call);
    if (!match) continue;
    out.push({ line: lineOf(lines, i), args: match[1].trim().split(/\s+/) });
  }
  return out;
}

/**
 * Resolve one token to something this scan can name.
 * Returns {kind: "path"} | {kind: "self-file"} | {kind: "self-dir"} | {kind: "env"} |
 *         {kind: "param"} | {kind: "absolute"} | {kind: "runtime"} | {kind: "unknown"}.
 */
function resolveToken(token, ctx, line, depth) {
  if (depth > 12) return { kind: "unknown", why: "resolution went too deep" };
  const clean = stripQuotes(token).trim().replace(/[);]+$/, "");
  if (!clean) return { kind: "unknown", why: "an empty target" };
  if (clean === "$0" || clean === "${BASH_SOURCE[0]}" || clean === "$BASH_SOURCE") {
    return { kind: "self-file" };
  }
  const positional = clean.match(/^\$\{?(\d)(?:[:}].*)?$/);
  if (positional) {
    return { kind: "param", index: Number(positional[1]), fn: enclosingFunction(ctx.lines, line), raw: clean };
  }
  const bare = clean.match(/^\$\{?([A-Za-z_][A-Za-z0-9_]*)\}?$/);
  if (bare) return resolveVariable(bare[1], ctx, line, depth + 1);
  // A path with variables inside it: substitute the ones that have a fixed value in this file.
  return resolveExpression(clean, ctx, line, depth + 1);
}

function resolveExpression(clean, ctx, line, depth) {
  let text = clean;
  let sawEnvironment = null;
  let pendingDirectory = null;
  let sawRepoRoot = false;
  const names = new Set();
  for (const match of text.matchAll(/\$\{?([A-Za-z_][A-Za-z0-9_]*)\}?/g)) names.add(match[1]);
  for (const name of names) {
    if (ctx.selfDir.has(name)) {
      const directory = ctx.selfDir.get(name);
      if (directory === REPO_ROOT) {
        text = text.replace(new RegExp(String.raw`\$\{?${name}\}?`, "g"), "");
        continue;
      }
      pendingDirectory = directory;
      text = text.replace(new RegExp(String.raw`\$\{?${name}\}?`, "g"), SELF_DIR_TOKEN);
      continue;
    }
    const resolution = resolveVariable(name, ctx, line, depth + 1);
    if (resolution.kind === "self-dir" && resolution.directory === REPO_ROOT) {
      text = text.replace(new RegExp(String.raw`\$\{?${name}\}?`, "g"), "");
      sawRepoRoot = true;
      continue;
    }
    if (resolution.kind === "self-dir") {
      pendingDirectory = resolution.directory ?? ".";
      text = text.replace(new RegExp(String.raw`\$\{?${name}\}?`, "g"), SELF_DIR_TOKEN);
      continue;
    }
    if (resolution.kind === "path") {
      text = text.replace(new RegExp(String.raw`\$\{?${name}\}?`, "g"), resolution.path);
      continue;
    }
    if (resolution.kind === "env") sawEnvironment = name;
    if (resolution.kind === "runtime" || resolution.kind === "unknown") {
      return { kind: "runtime", why: resolution.why ?? `${name} has no fixed value in this file` };
    }
  }
  if (/\$/.test(text)) {
    if (sawEnvironment) return { kind: "env", name: sawEnvironment };
    if (/\$\(\s*mktemp|\$\(\s*date|\$\$/.test(text)) return { kind: "runtime", why: "built at run time" };
    const left = text.match(/\$\{?[A-Za-z_0-9]*/g) ?? [];
    return { kind: "unknown", why: `the target still holds ${left.join(", ") || "$"} after resolution` };
  }
  if (text.includes(SELF_DIR_TOKEN)) {
    // Already repository-relative once the directory the file computed is put back: do not join twice.
    const directory = posix.normalize(posix.join(ctx.dir === "." ? "" : ctx.dir, pendingDirectory ?? "."));
    return { kind: "path", path: posix.normalize(text.split(SELF_DIR_TOKEN).join(directory === "." ? "" : directory)) };
  }
  if (sawRepoRoot) text = text.replace(/^\/+/, "");
  if (text.startsWith("/")) return { kind: "absolute", path: text };
  // A bare word is a name or a command, not a path: joining it to the directory would invent one.
  if (!text.includes("/") && !SCRIPT_EXT.test(text)) return { kind: "unknown", why: `"${text}" is not a path` };
  // Repository-relative first: a path written from the repository root (source deploy/build/x.sh)
  // is not relative to the file that runs it, and joining it to the file's directory invents a path
  // that does not exist. Existence decides, rather than a guess about which spelling was meant.
  const fromRoot = posix.normalize(text.replace(/^\/+/, ""));
  if (ctx.exists(fromRoot)) return { kind: "path", path: fromRoot };
  return { kind: "path", path: posix.normalize(posix.join(ctx.dir === "." ? "" : ctx.dir, text)) };
}

function resolveVariable(name, ctx, line, depth) {
  if (depth > 12) return { kind: "unknown", why: "resolution went too deep" };
  if (ctx.selfDir.has(name)) return { kind: "self-dir", directory: ctx.selfDir.get(name) };
  if (readEnvironment(ctx.lines, name)) return { kind: "env", name };
  const assignments = (ctx.assigns.get(name) ?? []).filter((entry) => !/^(""|'')$/.test(entry.value));
  if (!assignments.length) {
    return { kind: "unknown", why: `${name} is never assigned in this file` };
  }
  const first = assignments[0];
  if (/\$\(\s*mktemp/.test(first.value)) return { kind: "runtime", why: `${name} is a temp path (line ${first.line})` };
  if (first.value.startsWith("$(") && !/\$\(\s*cd\s+.*dirname/.test(first.value)) {
    return { kind: "runtime", why: `${name} is built by a command substitution (line ${first.line})` };
  }
  const resolved = resolveToken(first.value, ctx, first.line, depth + 1);
  return resolved.kind === "param" ? { ...resolved, name, assignedAt: first.line } : resolved;
}

/* ------------------------------------------------------------------ *
 * The rules
 *
 * A rule is a statement about a CLASS of call, and it is applied only when its conditions are
 * checked here and hold. A rule that lets a call through by name - this file, this variable - is an
 * exemption with better prose, which is the defect the whole change exists to remove, one level
 * down. So each rule returns why it applied, and the gate prints that next to the site.
 * ------------------------------------------------------------------ */
export const RULES = [
  {
    id: "env-script-proved-and-hashed",
    name: "a script read from the environment runs only after the file proves it executable and hashes it",
    statement:
      "A script path read from the environment may be run when the file proves it executable and hashes it before the call: the run is then of bytes the file identified, not of whatever the variable happened to hold.",
    check({ resolution, ctx, line }) {
      if (resolution.kind !== "env") return { ok: false };
      const name = resolution.name;
      const above = ctx.lines.slice(0, line - 1);
      const executable = new RegExp(String.raw`-x\s+"?\$\{?${name}\b`);
      const hashed = new RegExp(String.raw`sha256sum[^\n]*\$\{?${name}\b|\$\{?${name}\b[^\n]*sha256sum`);
      const executableLine = above.findIndex((text) => executable.test(text));
      const hashedLine = above.findIndex((text) => hashed.test(text));
      if (executableLine === -1) {
        return {
          ok: false,
          why: `${name} is read from the environment, and nothing above line ${line} proves it executable, so this call runs a path the file never checked`,
        };
      }
      if (hashedLine === -1) {
        return {
          ok: false,
          why: `${name} is read from the environment, and nothing above line ${line} hashes it, so nothing here says which bytes run`,
        };
      }
      return {
        ok: true,
        why: `${name} is read from the environment (line ${readEnvironmentLine(ctx.lines, name)}), line ${executableLine + 1} proves it executable and line ${hashedLine + 1} hashes it`,
      };
    },
  },
  {
    id: "helper-script-parameter",
    name: "a helper runs the script its caller names, and a call to the helper fixes which file that is",
    statement:
      "A helper may run the script it is given as a parameter when that parameter is positional and a call to the helper passes a path this scan resolves to a file in the repository: the script under test is the helper's input, and its identity is fixed at the call.",
    check({ resolution, ctx }) {
      if (resolution.kind !== "param") return { ok: false };
      const { fn, index, raw } = resolution;
      if (!fn) {
        return { ok: false, why: `${raw} is a positional parameter of the script itself, not of a helper that takes the script under test` };
      }
      const sources = argumentSources(ctx, fn, index, 0, new Set());
      if (!sources.length) {
        return {
          ok: false,
          why: `${raw} is ${fn}'s parameter ${index}, and no call to ${fn} passes a path this scan can resolve, so nothing fixes which script runs`,
        };
      }
      const [source] = sources;
      // The evidence names the SLOT, not a line number: the flag that fixes the value is structural,
      // and a line number in prose is the shape this change exists to remove.
      const slot = source.flag ? `its ${source.flag} argument` : `its argument ${index}`;
      return { ok: true, why: `${raw} is ${fn}'s parameter ${index}, and ${slot} resolves to ${source.path}` };
    },
  },
];

function readEnvironmentLine(lines, name) {
  const selfReference = new RegExp(String.raw`^\$\{${name}[:-]`);
  const emptinessTest = new RegExp(String.raw`\[\s*-z\s+"?\$\{?${name}\b`);
  for (let i = 0; i < lines.length; i++) {
    const assign = lines[i].match(ASSIGN_RE);
    if (assign && assign[1] === name && selfReference.test(assign[2].trim().replace(/^["']/, ""))) return i + 1;
    if (emptinessTest.test(lines[i])) return i + 1;
  }
  return 0;
}

/** Paths that reach `fn`'s positional parameter `index`, following calls back through parameters. */
function argumentSources(ctx, fn, index, depth, seen, flag = null) {
  if (depth > 6 || seen.has(`${fn}#${index}`)) return [];
  seen.add(`${fn}#${index}`);
  const out = [];
  for (const call of callsOf(ctx.lines, fn)) {
    const argument = call.args[index - 1];
    if (!argument) continue;
    const resolution = resolveToken(argument, ctx, call.line, 0);
    // The flag that names the slot belongs to the outermost call: it is what a reader sees at the
    // call that fixes which script runs, and following a parameter one level in does not rename it.
    const local = call.args[index - 2];
    const slot = local && local.startsWith("--") ? local : flag;
    if (resolution.kind === "path") out.push({ line: call.line, path: resolution.path, flag: slot });
    else if (resolution.kind === "param" && resolution.fn) {
      out.push(...argumentSources(ctx, resolution.fn, resolution.index, depth + 1, seen, slot));
    }
  }
  return out;
}

/* ------------------------------------------------------------------ *
 * The scan
 * ------------------------------------------------------------------ */

/** Text with comment lines blanked, so line numbers survive. */
export function blankComments(text) {
  return text
    .split("\n")
    .map((line) => (/^\s*(#|\/\/)/.test(line) ? "" : line))
    .join("\n");
}

/**
 * Classify every interpreter call in one shell guard.
 * Returns { file, sites, ran: Set<path> } where `ran` is every repository path the file runs.
 */
export function analyseShell(file, text, options = {}) {
  const lines = blankComments(text).split("\n");
  const { assigns, selfDir } = readAssignments(lines);
  const ctx = { file, lines, assigns, selfDir, dir: posix.dirname(file), exists: options.exists ?? (() => false) };
  const sites = [];
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (!line.trim()) continue;
    INTERP_RE.lastIndex = 0;
    for (const match of line.matchAll(INTERP_RE)) {
      const interpreter = match[1];
      const target = match[2];
      // A flag is not a target: "bash -c <string>" and "python3 -c <string>" run code, not a file,
      // and a redirection is not an execution.
      if (/^[<>|&-]/.test(target)) continue;
      const resolution = resolveToken(target, ctx, lineOf(lines, i), 0);
      const site = { file, line: lineOf(lines, i), interpreter, target, resolution };
      if (resolution.kind === "path") {
        if (SCRIPT_EXT.test(resolution.path)) {
          sites.push({ ...site, outcome: "seen", path: resolution.path });
        } else {
          sites.push({ ...site, outcome: "out-of-scope", why: "the target is not a script path" });
        }
        continue;
      }
      if (resolution.kind === "self-file") {
        sites.push({ ...site, outcome: "seen", path: file });
        continue;
      }
      if (resolution.kind === "self-dir" && resolution.directory === REPO_ROOT) {
      text = text.replace(new RegExp(String.raw`\$\{?${name}\}?`, "g"), "");
      sawRepoRoot = true;
      continue;
    }
    if (resolution.kind === "self-dir") {
        sites.push({ ...site, outcome: "out-of-scope", why: "the target is the file's own directory" });
        continue;
      }
      if (resolution.kind === "absolute") {
        sites.push({ ...site, outcome: "out-of-scope", why: `an absolute path outside the repository (${resolution.path})` });
        continue;
      }
      if (resolution.kind === "param" && !resolution.fn) {
        // A positional parameter of the script ITSELF is supplied by whoever invokes it on the
        // command line, so the file cannot fix it and no rule can name it. Counted and named as
        // out of scope rather than guessed at - and stated in the header as a limit of this scan.
        sites.push({ ...site, outcome: "out-of-scope", why: "a positional parameter of the script itself, supplied by its caller" });
        continue;
      }
      if (resolution.kind === "runtime") {
        sites.push({ ...site, outcome: "out-of-scope", why: resolution.why });
        continue;
      }
      for (const rule of RULES) {
        const verdict = rule.check({ resolution, ctx, line: lineOf(lines, i) });
        if (verdict.ok) {
          sites.push({ ...site, outcome: "allowed", rule, why: verdict.why });
          break;
        }
        if (!site.rejected) site.rejected = [];
        site.rejected.push({ rule, why: verdict.why });
      }
      if (sites[sites.length - 1]?.line === lineOf(lines, i) && sites[sites.length - 1]?.target === target) continue;
      sites.push({
        ...site,
        outcome: "not-proven",
        why: (site.rejected ?? []).map((entry) => entry.why).filter(Boolean).join("; ")
          || (resolution.kind === "env"
            ? `${resolution.name} is read from the environment and no rule holds for this call`
            : resolution.kind === "param"
              ? `${resolution.raw} is a parameter and no rule holds for this call`
              : resolution.why ?? "the target cannot be resolved"),
        rejected: site.rejected ?? [],
      });
    }
  }
  const ran = new Set(sites.filter((site) => site.outcome === "seen" && site.path !== file).map((site) => site.path));
  return { file, sites, ran };
}
