import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

/**
 * Guard: every path that builds the frontend carries a commit identity.
 *
 * On 20 Dec 2026 branch fix/deterministic-build-id made generateBuildId throw when
 * it can derive neither RELEASE_ID nor a git commit, so that two builds of one
 * commit cannot produce different output paths. The branch's own container build
 * then failed: frontend/Dockerfile runs `npm run build` with no .git in the build
 * context and passed no RELEASE_ID, so the guard fired inside the guard's own PR
 * and the only thing that noticed was a red CI job forty minutes in.
 *
 * The behaviour was right and the wiring was wrong. This test exercises both:
 *   - the guard, in a child process, with and without an identity (fast, no image);
 *   - the wiring, statically, so a Dockerfile or workflow that drops the identity
 *     fails here in seconds instead of in the container job.
 *
 * The Dockerfile must NOT default RELEASE_ID to a placeholder: a fixed or random id
 * in an artefact defeats the reason the identity exists, so absence has to stop the
 * build rather than quietly satisfy it.
 */

const here = path.dirname(fileURLToPath(import.meta.url));
const frontendDir = path.resolve(here, "..");
const repoDir = path.resolve(frontendDir, "..");
const configPath = path.join(frontendDir, "next.config.mjs");

function runBuildId(env) {
  const script = `
    const config = (await import(${JSON.stringify(configPath)})).default;
    try {
      const id = await config.generateBuildId();
      process.stdout.write(JSON.stringify({ ok: true, id: String(id) }));
    } catch (e) {
      process.stdout.write(JSON.stringify({ ok: false, message: String((e && e.message) || e) }));
    }
  `;
  const res = spawnSync(process.execPath, ["--input-type=module", "-e", script], {
    cwd: frontendDir,
    env,
    encoding: "utf8",
    timeout: 120000,
  });
  assert.equal(res.status, 0, `child process failed: ${res.stderr || res.stdout}`);
  return JSON.parse(res.stdout.trim());
}

test("the build id IS the release identity when one is set", () => {
  const out = runBuildId({ ...process.env, RELEASE_ID: "abc12345" });
  assert.equal(out.ok, true, `expected an id, got: ${out.message}`);
  assert.equal(out.id, "abc12345");
});

test("the build STOPS when neither RELEASE_ID nor a git commit is available", () => {
  // The container case: no identity in the environment, and no git to read one from.
  const out = runBuildId({ ...process.env, RELEASE_ID: "", PATH: "/nonexistent" });
  assert.equal(out.ok, false, "a build with no identity must not produce an id");
  assert.match(out.message, /BUILD STOPPED: BUILD_ID cannot be derived from a commit/);
});

test("the frontend image carries the identity into the build stage", () => {
  const dockerfile = fs.readFileSync(path.join(frontendDir, "Dockerfile"), "utf8");
  const lines = dockerfile.split("\n");
  const start = lines.findIndex((l) => /^FROM\s+deps\s+AS\s+builder\b/.test(l));
  assert.ok(start >= 0, "Dockerfile has no builder stage");
  const end = lines.findIndex((l, i) => i > start && /^FROM\s+/.test(l));
  const builder = lines.slice(start, end === -1 ? undefined : end).join("\n");

  assert.match(builder, /^ARG RELEASE_ID(="")?$/m, "builder stage must declare ARG RELEASE_ID");
  assert.match(builder, /^ENV RELEASE_ID=\$RELEASE_ID$/m, "builder stage must export RELEASE_ID to the build");

  const declared = builder.match(/^ARG RELEASE_ID=(.*)$/m);
  assert.ok(declared, "ARG RELEASE_ID must be declared with an empty default");
  assert.ok(
    ["", '""', "''"].includes(declared[1].trim()),
    `RELEASE_ID must not default to a placeholder; absence has to stop the build (got ${declared[1].trim()})`,
  );
});

test("the container job passes the commit as RELEASE_ID", () => {
  const workflow = fs.readFileSync(path.join(repoDir, ".github", "workflows", "ci.yml"), "utf8");
  const buildLine = workflow
    .split("\n")
    .find((l) => l.includes("docker build") && l.includes("frontend/Dockerfile"));
  assert.ok(buildLine, "the container job no longer builds frontend/Dockerfile");
  assert.match(buildLine, /--build-arg RELEASE_ID=/, "the container build must pass RELEASE_ID");
  assert.match(buildLine, /GITHUB_SHA/, "the container build must pass the commit, not a constant");
});
