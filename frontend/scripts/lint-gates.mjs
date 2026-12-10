// Run every gate in the lint chain, unconditionally, and report one line per
// gate. The chain itself stays in package.json as "lint:serial", so this file
// adds, removes, reorders and weakens nothing: it only stops one failing gate
// from hiding every gate behind it.
//
// Exit status is non-zero if any gate failed, so `npm run lint` keeps its
// meaning for CI.
import { spawn } from "node:child_process";
import { readFileSync } from "node:fs";
import path from "node:path";

const ROOT = path.resolve(import.meta.dirname, "..");
const { scripts } = JSON.parse(readFileSync(path.join(ROOT, "package.json"), "utf8"));

const leaves = [];
function expand(name) {
  for (const raw of (scripts[name] || "").split("&&")) {
    const part = raw.trim();
    if (!part) continue;
    const nested = /^npm run ([A-Za-z0-9:_-]+)$/.exec(part);
    if (nested) {
      expand(nested[1]);
      continue;
    }
    leaves.push({ owner: name, command: part });
  }
}
expand("lint:serial");

if (leaves.length === 0) {
  console.error("lint:serial expanded to zero gates; refusing to report a pass");
  process.exit(1);
}

const env = {
  ...process.env,
  PATH: path.join(ROOT, "node_modules/.bin") + path.delimiter + (process.env.PATH || ""),
};
const total = leaves.length;
const failures = [];
const startedAt = Date.now();

function run(command) {
  return new Promise((resolve) => {
    const child = spawn(command, { cwd: ROOT, env, shell: true });
    let output = "";
    child.stdout.on("data", (chunk) => { output += chunk; });
    child.stderr.on("data", (chunk) => { output += chunk; });
    child.on("error", (error) => resolve({ code: -1, signal: null, output: String(error) }));
    child.on("close", (code, signal) => resolve({ code, signal, output }));
  });
}

for (const [index, leaf] of leaves.entries()) {
  const { code, signal, output } = await run(leaf.command);
  const passed = code === 0;
  console.log(`${passed ? "PASS" : "FAIL"} ${String(index + 1).padStart(2, "0")}/${total}  ${leaf.command}`);
  if (!passed) failures.push({ ...leaf, code, signal, output });
}

const seconds = ((Date.now() - startedAt) / 1000).toFixed(1);

if (failures.length === 0) {
  console.log(`\n${total}/${total} gates passed in ${seconds}s`);
  process.exit(0);
}

console.log(`\n${failures.length} of ${total} gates failed in ${seconds}s`);
for (const failure of failures) {
  const lines = failure.output.trimEnd().split("\n");
  const shown = lines.slice(-80);
  console.log(`\n===== FAILED: ${failure.command} (exit ${failure.code}${failure.signal ? `, signal ${failure.signal}` : ""}) =====`);
  if (lines.length > shown.length) console.log(`(last ${shown.length} of ${lines.length} lines)`);
  console.log(shown.join("\n"));
}
process.exit(1);
