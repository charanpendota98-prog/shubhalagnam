/**
 * Static coverage guards:
 *   1. no component is written and then forgotten (dead UI),
 *   2. no lib module is unreachable from the app or from a test,
 *   3. every API path the frontend calls really exists on the backend.
 *
 * These are cheap structural checks that run on every CI pass; the behavioural
 * suites (scripts/*.test.mjs, backend tests) cover what the code actually does.
 */
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const SRC = path.join(ROOT, "src");

function walk(dir) {
  const out = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      if (["node_modules", ".next", ".git"].includes(entry.name)) continue;
      out.push(...walk(full));
    } else if (entry.isFile()) {
      out.push(full);
    }
  }
  return out;
}

const SOURCE_FILES = walk(SRC).filter((file) => /\.(ts|tsx|mjs)$/.test(file));
const TEST_FILES = fs
  .readdirSync(path.join(ROOT, "scripts"))
  .filter((name) => name.endsWith(".test.mjs"))
  .map((name) => path.join(ROOT, "scripts", name));

const sourceText = new Map(SOURCE_FILES.map((file) => [file, fs.readFileSync(file, "utf8")]));
const testText = TEST_FILES.map((file) => fs.readFileSync(file, "utf8")).join("\n");

const usageText = (except) =>
  [...sourceText].filter(([file]) => file !== except).map(([, text]) => text).join("\n");

test("every component is mounted or imported somewhere — no dead UI", () => {
  const components = SOURCE_FILES.filter((file) =>
    file.startsWith(path.join(SRC, "components")),
  );
  assert.ok(components.length > 40, `expected the component library, found ${components.length}`);
  const orphans = [];
  for (const file of components) {
    const name = path.basename(file).replace(/\.(tsx|ts)$/, "");
    const used = new RegExp(`\\b${name}\\b`).test(usageText(file));
    if (!used) orphans.push(path.relative(ROOT, file));
  }
  assert.deepEqual(orphans, [], `components nothing imports:\n${orphans.join("\n")}`);
});

test("every lib module is reachable from the app or from a test", () => {
  const modules = SOURCE_FILES.filter((file) => file.startsWith(path.join(SRC, "lib")));
  assert.ok(modules.length > 20, `expected the lib directory, found ${modules.length}`);
  const orphans = [];
  for (const file of modules) {
    const name = path.basename(file).replace(/\.(tsx|ts|mjs)$/, "");
    const inApp = new RegExp(`\\b${name}\\b`).test(usageText(file));
    const inTests = new RegExp(`\\b${name}\\b`).test(testText);
    if (!inApp && !inTests) orphans.push(path.relative(ROOT, file));
  }
  assert.deepEqual(orphans, [], `lib modules nothing references:\n${orphans.join("\n")}`);
});

function backendRoutePathsFromInventory(inventory) {
  const paths = new Set();
  for (const line of inventory.split(/\r?\n/)) {
    const row = line.match(/^\|\s*[A-Z]+\s*\|\s*`([^`]+)`\s*\|/);
    if (row) paths.add(row[1].replace(/\/$/, ""));
  }
  return paths;
}

function apiPathMatchesRoute(apiPath, routePath) {
  const requested = apiPath.split("/").filter(Boolean);
  const route = routePath.split("/").filter(Boolean);
  let index = 0;
  for (; index < route.length; index++) {
    const part = route[index];
    if (part.startsWith("{") && part.endsWith("}")) {
      if (part.includes(":path")) return index < requested.length;
      if (index >= requested.length) return false;
    } else if (requested[index] !== part) {
      return false;
    }
  }
  return index === requested.length;
}

function missingApiPaths(called, routes) {
  return called.filter((apiPath) => ![...routes].some((route) => apiPathMatchesRoute(apiPath, route)));
}

function frontendApiPaths() {
  const called = new Set();
  for (const text of sourceText.values()) {
    for (const match of text.matchAll(/["'`]\/(api)\/[A-Za-z0-9_\-/{}$.[\]]+["'`]/g)) {
      const value = match[0].slice(1, -1);
      if (value.includes("${")) continue;
      called.add(value.split("?")[0].replace(/\/$/, ""));
    }
  }
  return [...called];
}

const ROUTE_INVENTORY = path.join(ROOT, "..", "docs", "ROUTE_INVENTORY.md");
const routeInventoryText = fs.readFileSync(ROUTE_INVENTORY, "utf8");
const backendRoutePaths = backendRoutePathsFromInventory(routeInventoryText);
const frontendApiCallPaths = frontendApiPaths();

test("every frontend API path exists in the generated backend route inventory", () => {
  assert.ok(backendRoutePaths.size >= 400, `expected the generated backend route inventory, found ${backendRoutePaths.size}`);
  assert.ok(frontendApiCallPaths.length > 20, `expected frontend API calls, found ${frontendApiCallPaths.length}`);
  const missing = missingApiPaths(frontendApiCallPaths, backendRoutePaths);
  assert.deepEqual(missing, [], `frontend calls endpoints absent from docs/ROUTE_INVENTORY.md:\n${missing.join("\n")}`);
});

test("the API route check detects a removed real route", () => {
  const probe = frontendApiCallPaths
    .map((apiPath) => ({ apiPath, routes: [...backendRoutePaths].filter((route) => apiPathMatchesRoute(apiPath, route)) }))
    .find(({ routes }) => routes.length === 1);
  assert.ok(probe, "expected at least one frontend API path with a unique backend route");
  const withoutRoute = new Set(backendRoutePaths);
  withoutRoute.delete(probe.routes[0]);
  assert.ok(missingApiPaths([probe.apiPath], withoutRoute).includes(probe.apiPath),
    `removing ${probe.routes[0]} did not make ${probe.apiPath} fail coverage`);
});
