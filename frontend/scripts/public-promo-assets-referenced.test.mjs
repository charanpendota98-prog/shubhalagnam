import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const frontend = path.resolve(here, "..");
const publicRoot = path.join(frontend, "public");
const notUsageManifests = new Set([
  path.join(frontend, "src/proxy.ts"),
  path.join(publicRoot, "sw.js"),
]);
const textExtensions = new Set([
  ".cjs", ".conf", ".css", ".html", ".js", ".json", ".md", ".mjs",
  ".py", ".sh", ".toml", ".ts", ".tsx", ".txt", ".webmanifest",
  ".xml", ".yaml", ".yml",
]);
const configNames = new Set([
  ".dockerignore", ".gitignore", "Dockerfile", "eslint.config.mjs",
  "next.config.mjs", "package-lock.json", "package.json",
  "playwright.config.ts", "playwright.workspace.config.ts",
  "postcss.config.mjs", "tailwind.config.mjs", "tsconfig.json",
]);

function walk(directory) {
  if (!fs.existsSync(directory)) return [];
  return fs.readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
    const full = path.join(directory, entry.name);
    return entry.isDirectory() ? walk(full) : [full];
  });
}

function publicVisualCandidates() {
  const promo = walk(path.join(publicRoot, "promo"));
  const rootPortraits = fs.readdirSync(publicRoot, { withFileTypes: true })
    .filter((entry) => entry.isFile() && /^dp-.*\.png$/i.test(entry.name))
    .map((entry) => path.join(publicRoot, entry.name));
  return [...promo, ...rootPortraits].sort();
}

function referenceFiles() {
  const files = new Set();
  for (const directory of [
    path.join(frontend, "src"),
    path.join(frontend, "tests"),
    path.join(frontend, "scripts"),
  ]) {
    for (const file of walk(directory)) {
      if (textExtensions.has(path.extname(file).toLowerCase()) && !notUsageManifests.has(file)) {
        files.add(file);
      }
    }
  }
  for (const entry of fs.readdirSync(frontend, { withFileTypes: true })) {
    if (!entry.isFile()) continue;
    const full = path.join(frontend, entry.name);
    if (configNames.has(entry.name) || /\.config\.[cm]?js$/.test(entry.name)) files.add(full);
  }
  return [...files];
}

function relative(file) {
  return path.relative(path.resolve(frontend, ".."), file).split(path.sep).join("/");
}

test("every public promo and root dp image has a source, test, script, or config reference", () => {
  const sources = referenceFiles().map((file) => fs.readFileSync(file, "utf8"));
  const unreferenced = publicVisualCandidates().filter((asset) => {
    const basename = path.basename(asset);
    return !sources.some((source) => source.includes(basename));
  });
  assert.deepEqual(
    unreferenced.map(relative),
    [],
    `unreferenced public promo/default-avatar files (proxy and service-worker lists do not count as use):\n${unreferenced.map(relative).join("\n")}`,
  );
});

test("proxy and service-worker image lists only name files that exist in public", () => {
  const manifests = [
    path.join(frontend, "src/proxy.ts"),
    path.join(publicRoot, "sw.js"),
  ];
  const assetUrl = /["'](\/[^"']+\.(?:png|jpe?g|webp|avif|gif|svg|mp4|webm))["']/gi;
  for (const manifest of manifests) {
    const source = fs.readFileSync(manifest, "utf8");
    for (const [, url] of source.matchAll(assetUrl)) {
      assert.ok(
        fs.existsSync(path.join(publicRoot, url.slice(1))),
        `${relative(manifest)} names missing public asset ${url}`,
      );
    }
  }
});
