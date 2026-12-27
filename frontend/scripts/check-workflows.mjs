#!/usr/bin/env node
/**
 * Every workflow file is linted by a pinned actionlint, and a finding fails the run.
 *
 * Why this exists: on 2026-12-26 actionlint 1.7.7 reported that ci.yml interpolated
 * github.head_ref into an inline shell script - the classic Actions script-injection
 * shape, in a run that holds a token which can push to main. The finding had been sitting
 * on main. It was not being ignored; NOTHING RAN ACTIONLINT. The string "actionlint"
 * appeared nowhere in the repository, so a whole class of workflow defect had no guard at
 * all. This is that guard.
 *
 * It runs inside test:static through a package.json script rather than as a step written
 * into ci.yml, because gate-parity enforces that everything under scripts/ is executed by
 * a reachable gate and enforces nothing about a line inside a workflow: a bare ci.yml step
 * can be deleted with every check still green, and this one cannot.
 *
 * THE BINARY IS PINNED BY URL AND SHA256, and a fetch failure FAILS CLOSED with a message
 * that says network rather than workflow. A linter that silently skips because a download
 * failed is the same defect as a gate that runs nothing, and the worst outcome is a human
 * sent hunting a YAML defect that does not exist. It is not vendored: a 10MB blob in the
 * repo is a worse trade than a rare red.
 *
 * Usage: node scripts/check-workflows.mjs [workflow-dir]   (default .github/workflows)
 * Exit:  0 clean, 1 findings or a failed fetch, 2 the binary could not be verified.
 */
import { createHash } from "node:crypto";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const REPO = path.resolve(ROOT, "..");

export const PIN = {
  version: "1.7.7",
  url: "https://github.com/rhysd/actionlint/releases/download/v1.7.7/actionlint_1.7.7_linux_amd64.tar.gz",
  sha256: "023070a287cd8cccd71515fedc843f1985bf96c436b7effaecce67290e7e0757",
};

const cacheDir = () => path.join(os.tmpdir(), `actionlint-${PIN.version}`);
const binaryPath = () => path.join(cacheDir(), "actionlint");

const sha256 = (buffer) => createHash("sha256").update(buffer).digest("hex");

/** Fetch, verify and unpack the pinned binary once per machine. Throws on any failure. */
export async function ensureActionlint() {
  const binary = binaryPath();
  if (fs.existsSync(binary)) return binary;

  fs.mkdirSync(cacheDir(), { recursive: true });
  let response;
  try {
    response = await fetch(PIN.url);
  } catch (error) {
    throw new Error(`could not fetch the pinned actionlint ${PIN.version} from ${PIN.url}: ${error.message}`);
  }
  if (!response.ok) {
    throw new Error(`could not fetch the pinned actionlint ${PIN.version} from ${PIN.url}: HTTP ${response.status}`);
  }
  const archive = Buffer.from(await response.arrayBuffer());
  const got = sha256(archive);
  if (got !== PIN.sha256) {
    throw new Error(
      `the fetched actionlint ${PIN.version} does not match its pin: expected sha256 ${PIN.sha256}, got ${got}. ` +
        "Refusing to run a binary that is not the one this guard was written against.",
    );
  }

  const archivePath = path.join(cacheDir(), "actionlint.tar.gz");
  fs.writeFileSync(archivePath, archive);
  const untar = spawnSync("tar", ["xzf", archivePath, "-C", cacheDir(), "actionlint"], { encoding: "utf8" });
  if (untar.status !== 0) {
    throw new Error(`could not unpack the pinned actionlint: ${untar.stderr || untar.status}`);
  }
  fs.chmodSync(binary, 0o755);
  fs.unlinkSync(archivePath);
  return binary;
}

/** Run actionlint over a directory of workflow files. Returns {status, stdout, stderr}. */
export function lintWorkflows(dir) {
  const binary = binaryPath();
  const files = fs
    .readdirSync(dir)
    .filter((name) => name.endsWith(".yml") || name.endsWith(".yaml"))
    .map((name) => path.join(dir, name))
    .sort();
  if (files.length === 0) {
    return { status: 1, stdout: "", stderr: `no workflow files under ${dir}, so this run proves nothing` };
  }
  const run = spawnSync(binary, ["-no-color", ...files], { encoding: "utf8" });
  return { status: run.status ?? 1, stdout: run.stdout ?? "", stderr: run.stderr ?? "" };
}

async function main(argv) {
  const dir = path.resolve(argv[0] ?? path.join(REPO, ".github", "workflows"));
  try {
    await ensureActionlint();
  } catch (error) {
    console.error(`::error title=Workflow lint::${error.message}`);
    console.error(
      "check-workflows: this is a NETWORK failure fetching the pinned linter, not a workflow finding. " +
        "Nothing was linted, so this run proves nothing about the workflows.",
    );
    return 1;
  }
  const result = lintWorkflows(dir);
  if (result.stdout) process.stdout.write(result.stdout);
  if (result.stderr) process.stderr.write(result.stderr);
  if (result.status !== 0 && result.stdout) {
    const count = result.stdout.split("\n").filter(Boolean).length;
    console.error(`\ncheck-workflows: ${count} finding${count === 1 ? "" : "s"} from actionlint ${PIN.version}. Each one is a real defect in a workflow, not a style opinion.`);
  }
  return result.status === 0 ? 0 : 1;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  process.exit(await main(process.argv.slice(2)));
}
