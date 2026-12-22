/**
 * Prove which server the gate is talking to before any spec runs.
 *
 * WHY THIS EXISTS
 * An evening of visual frames was produced against `next dev` because a config
 * default was the wrong way round, and the frames looked exactly like evidence.
 * The config fix (VISUAL_PRODUCTION starts the standalone server production runs)
 * stops that particular mistake; it does not stop the next one, because nothing
 * asserted that the server which came up is the build that was built. A gate that
 * starts the right server without proving which server answered is the same class
 * of defect it was fixing.
 *
 * WHAT THIS DOES
 *   production run (VISUAL_PRODUCTION=1): the served build id must equal
 *     .next/BUILD_ID. A dev server has no stable build id, a stale server has a
 *     different one, and a server serving someone else's build has a different one.
 *   anything else: fail, unless VISUAL_ALLOW_DEV=1 is set deliberately. Frames from
 *     a dev server are for authoring specs, never for evidence.
 *
 * The check is two probes, because either alone can pass for the wrong reason: a
 * build-specific asset path that only exists in this build, and the build id
 * appearing in the served HTML.
 */
import { readFileSync } from "node:fs";
import { execFileSync } from "node:child_process";
import path from "node:path";

const BUILD_ID_FILE = ".next/BUILD_ID";

function readBuildId(root: string): string | null {
  try {
    return readFileSync(path.join(root, BUILD_ID_FILE), "utf8").trim();
  } catch {
    return null;
  }
}


/** Which commit is being gated, and where that answer came from - the message must say both. */
function expectedRelease(rootDir: string): { id: string; source: string } {
  const explicit = (process.env.RELEASE_ID || "").trim();
  if (explicit) return { id: explicit, source: "RELEASE_ID" };
  // In CI the commit being gated is GITHUB_SHA. The worktree HEAD is the fallback,
  // and it is the weaker of the two: a stale checkout would name its own commit.
  const sha = (process.env.GITHUB_SHA || "").trim();
  if (sha) return { id: sha.slice(0, 8), source: "GITHUB_SHA" };
  try {
    const out = execFileSync("git", ["rev-parse", "--short=8", "HEAD"], {
      cwd: rootDir,
      encoding: "utf8",
    }).trim();
    if (out) return { id: out, source: "git rev-parse --short=8 HEAD in the worktree" };
  } catch {
    /* fall through */
  }
  return { id: "", source: "nothing" };
}

export default async function globalSetup(config: { rootDir?: string; projects?: unknown }) {
  // Playwright hands us rootDir = testDir, not the app root, so the app root is one
  // level up. VISUAL_APP_ROOT exists for the case where tests/ moves.
  const testDir = (config as { rootDir?: string }).rootDir ?? process.cwd();
  const rootDir = process.env.VISUAL_APP_ROOT || path.resolve(testDir, "..");
  const baseURL = process.env.VISUAL_BASE_URL || `http://127.0.0.1:${process.env.VISUAL_PORT || 3100}`;
  /* Same resolution as playwright.config.ts: production is the default and a dev
     server is an explicit opt-in. Before this, the config could start the
     production server while this file still called the run "not production" and
     refused it - the two have to agree, or the default change is half applied. */
  const devServer =
    process.env.VISUAL_DEV_SERVER === "1" || process.env.VISUAL_PRODUCTION === "0";
  const production = !devServer;
  const allowDev = process.env.VISUAL_ALLOW_DEV === "1";

  if (!production && !allowDev) {
    throw new Error(
      [
        "This run is NOT against a production build, so its results are not evidence.",
        `baseURL: ${baseURL}`,
        "",
        "Set VISUAL_PRODUCTION=1 to run against the standalone server production runs,",
        "or VISUAL_ALLOW_DEV=1 if you are authoring specs against `next dev` and will",
        "not use the frames as evidence.",
      ].join("\n"),
    );
  }
  if (!production) return;

  const expected = readBuildId(rootDir);
  if (!expected) {
    throw new Error(
      `VISUAL_PRODUCTION=1 but ${BUILD_ID_FILE} is missing under ${rootDir}: nothing was built, so there is no build to prove.`,
    );
  }

  const assetUrl = `${baseURL}/_next/static/${expected}/_buildManifest.js`;
  const asset = await fetch(assetUrl).catch(() => null);
  const assetServed = Boolean(asset && asset.ok);

  let htmlHasId = false;
  try {
    const page = await fetch(`${baseURL}/`);
    const html = await page.text();
    htmlHasId = html.includes(expected);
  } catch {
    htmlHasId = false;
  }

  if (!assetServed && !htmlHasId) {
    // Say what is actually being served, not just that it differs: the next person
    // needs to know whether this is a dev server, a stale server, or the wrong port.
    // Say what is actually being served, not just that it differs. A dev server has
    // a development build manifest; a production server that is not this build has a
    // different id. Distinguishing the two is what tells the next person whether to
    // fix the port or fix the build.
    let servedHint = "no response";
    try {
      const page = await fetch(`${baseURL}/`);
      const html = await page.text();
      const stated = /"buildId":"([^"]+)"/.exec(html);
      const pathId = /\/_next\/static\/(?!chunks\/|css\/|media\/|webpack)([^/"]+)\//.exec(html);
      const served = stated ? stated[1] : pathId ? pathId[1] : "";
      const devProbe = await fetch(`${baseURL}/_next/static/development/_buildManifest.js`).catch(() => null);
      const isDev = Boolean(devProbe && devProbe.ok);
      if (isDev) servedHint = `a dev server (it serves /_next/static/development/)`;
      else if (served) servedHint = `a production build with id ${served}`;
      else servedHint = "a production server whose build id is not stated in the page";
    } catch {
      servedHint = `nothing listening at ${baseURL}`;
    }
    throw new Error(
      [
        "The server the gate is talking to is not the build that was built.",
        `expected build id: ${expected} (from ${BUILD_ID_FILE})`,
        `baseURL:           ${baseURL}`,
        `served:            ${servedHint}`,
        `probed:            ${assetUrl} and ${baseURL}/`,
        "",
        "A proof taken on the wrong server is not a proof. Fix the server or the port;",
        "do not skip this by setting VISUAL_ALLOW_DEV=1 on a run you intend to cite.",
      ].join("\n"),
    );
  }

  // Second question, and the one the build id cannot answer: is this build the code we
  // are gating? A stale .next from an earlier commit has a BUILD_ID file that agrees
  // with its own server, so the check above passes cleanly while both disagree with the
  // commit being shipped. /healthz states the release the artifact was BUILT at -
  // next.config bakes it from RELEASE_ID or `git rev-parse --short=8 HEAD` - so it
  // cannot be faked by the build directory agreeing with itself.
  const expectedRel = expectedRelease(rootDir);
  const health = await fetch(`${baseURL}/healthz`).catch(() => null);
  if (!health || !health.ok) {
    throw new Error(
      `The server at ${baseURL} did not answer /healthz (${health ? health.status : "no response"}), ` +
        `so the release it was built at cannot be checked. A gate that cannot see which build it is testing is not evidence.`,
    );
  }
  const servedRelease = String((await health.json()).release ?? "");
  if (!expectedRel.id) {
    // In CI one of the two is always set. Locally a build can sit outside a git
    // checkout (a copied worktree), and then there is nothing to compare against -
    // say so out loud rather than passing quietly or blocking every local run.
    if (process.env.GITHUB_ACTIONS) {
      throw new Error(
        `Cannot tell which commit is being gated: no RELEASE_ID, no GITHUB_SHA, and \`git rev-parse --short=8 HEAD\` failed under ${rootDir}.`,
      );
    }
    console.warn(
      `[global-setup] release check SKIPPED: no RELEASE_ID, no GITHUB_SHA and no git checkout under ${rootDir}. ` +
        `This run proves which build directory is served, not which commit.`,
    );
    return;
  }
  if (servedRelease !== expectedRel.id) {
    throw new Error(
      [
        "The server is a build of a DIFFERENT commit than the one being gated.",
        `expected release: ${expectedRel.id} (from ${expectedRel.source})`,
        `served release:   ${servedRelease || "(none: the build baked no release id)"}`,
        `baseURL:          ${baseURL}`,
        `build dir:        ${rootDir}`,
        "",
        "The BUILD_ID file and the server can agree with each other and both be stale;",
        "the release id is baked in at build time, so it is the only one of the three",
        "that cannot lie about which commit this artifact came from.",
      ].join("\n"),
    );
  }
}
