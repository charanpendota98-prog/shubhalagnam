/**
 * DirectorySeo JSON-LD guard.
 *
 * This file used to carry a hand-written map of every module the component
 * imports, plus a requireFromHere fallback. A new @/lib import in
 * DirectorySeo.tsx then needed a matching map entry, and when one was missing
 * the run failed as "Cannot find module '@/lib/...'", which reads as a broken
 * patch when it is a stale harness. On 21 December that cost a re-cut and a
 * gate cycle on a patch that was correct.
 *
 * So @/ specifiers now resolve the way the app resolves them, from the same
 * tsconfig.json "paths" table next build uses ("@/*" -> "./src/*"), with
 * relative imports resolved from the importing file and bare specifiers from
 * node_modules. A new import needs no map entry.
 *
 * `overrides` still exists, for the opposite reason: a test that wants
 * different behaviour, not a registry of every module. The one below feeds
 * hostile fixtures into getLocalizedPageMetadata so the escaping assertion has
 * something to escape.
 *
 * When a specifier cannot be resolved at all, the error says so and names the
 * harness as the cause, so the next person does not go hunting for a bug in the
 * component.
 */
import assert from "node:assert/strict";
import { readFileSync, statSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import ts from "typescript";

const frontendRoot = fileURLToPath(new URL("..", import.meta.url));
const srcRoot = join(frontendRoot, "src");
const requireFromHere = createRequire(import.meta.url);
const fixtures = { title: 'Directory </script> "quoted" & <example>', description: 'A & B' };
const componentPath = "components/DirectorySeo.tsx";
const componentFile = join(srcRoot, componentPath);

const tsconfig = JSON.parse(readFileSync(join(frontendRoot, "tsconfig.json"), "utf8"));

/** tsconfig.json "paths", in the app's own words, so there is one alias table. */
const aliases = Object.entries(tsconfig.compilerOptions.paths ?? {}).map(([pattern, [target]]) => ({
  prefix: pattern.replace(/\*$/, ""),
  wildcard: pattern.endsWith("*"),
  target,
}));

/** The app's own target and interop, with CommonJS + ReactJSX because this harness runs the emit through require(). */
const TRANSPILE = {
  module: ts.ModuleKind.CommonJS,
  jsx: ts.JsxEmit.ReactJSX,
  target: ts.ScriptTarget[tsconfig.compilerOptions.target] ?? ts.ScriptTarget.ES2017,
  esModuleInterop: tsconfig.compilerOptions.esModuleInterop ?? true,
  resolveJsonModule: tsconfig.compilerOptions.resolveJsonModule ?? true,
};

const EXTENSIONS = [".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".json"];
const SUFFIXES = ["", ...EXTENSIONS, ...EXTENSIONS.map((ext) => `/index${ext}`)];

function asFile(base) {
  for (const suffix of SUFFIXES) {
    const candidate = base + suffix;
    try {
      if (statSync(candidate).isFile()) return candidate;
    } catch {
      // not this one
    }
  }
  return null;
}

/** Where the app would find this specifier, or null when the harness cannot. Bare packages are node_modules' job. */
function resolveSpecifier(specifier, fromDir) {
  if (specifier.startsWith(".") || specifier.startsWith("/")) return asFile(resolve(fromDir, specifier));
  const alias = aliases.find(({ prefix }) => specifier.startsWith(prefix));
  if (!alias) return null;
  const mapped = alias.wildcard ? alias.target.replace("*", specifier.slice(alias.prefix.length)) : alias.target;
  return asFile(resolve(frontendRoot, mapped));
}

function unresolvable(specifier, importer) {
  const where = relative(frontendRoot, importer).split("\\").join("/");
  return new Error(
    `The directory-schema harness cannot resolve "${specifier}", imported by ${where}. ` +
      `This is the harness, not the patch: scripts/directory-schema.test.mjs resolves imports itself, ` +
      `through tsconfig.json "paths" and src/, and nothing there matches this specifier. ` +
      `If the module exists, the harness is stale and must be taught to load it; if it does not, the import is wrong.`,
  );
}

const moduleCache = new Map();

function loadDependency(specifier, importer) {
  const file = resolveSpecifier(specifier, dirname(importer));
  if (file) return evaluate(file);
  // A @/ or relative specifier the app's own paths do not cover is a harness
  // problem first, so say that instead of Node's bare "Cannot find module".
  if (specifier.startsWith("@/") || specifier.startsWith(".")) throw unresolvable(specifier, importer);
  return requireFromHere(specifier);
}

function evaluate(file, overrides = null, source = null) {
  if (!overrides) {
    const cached = moduleCache.get(file);
    if (cached) return cached.exports;
  }
  const module = { exports: {} };
  if (file.endsWith(".json")) {
    module.exports = JSON.parse(readFileSync(file, "utf8"));
    if (!overrides) moduleCache.set(file, module);
    return module.exports;
  }
  const { outputText } = ts.transpileModule(source ?? readFileSync(file, "utf8"), {
    fileName: file,
    compilerOptions: TRANSPILE,
  });
  const localRequire = (specifier) =>
    overrides && Object.hasOwn(overrides, specifier) ? overrides[specifier] : loadDependency(specifier, file);
  if (!overrides) moduleCache.set(file, module);
  new Function("require", "module", "exports", outputText)(localRequire, module, module.exports);
  return module.exports;
}

function load(path, overrides = {}) {
  return evaluate(join(srcRoot, path), overrides);
}

/** Every module specifier the file imports or re-exports, read from the syntax tree. */
function importSpecifiers(file) {
  const source = ts.createSourceFile(file, readFileSync(file, "utf8"), ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
  const specifiers = [];
  const visit = (node) => {
    if (
      (ts.isImportDeclaration(node) || ts.isExportDeclaration(node)) &&
      node.moduleSpecifier &&
      ts.isStringLiteral(node.moduleSpecifier)
    ) {
      specifiers.push(node.moduleSpecifier.text);
    }
    ts.forEachChild(node, visit);
  };
  visit(source);
  return specifiers;
}

/** Behaviour the test replaces on purpose. Not a list of the component's dependencies. */
const OVERRIDES = {
  "@/lib/metadata-i18n": { getLocalizedPageMetadata: () => fixtures },
};

test("directory route emits one script with escaped text that round-trips as JSON", () => {
  const { default: DirectorySeo } = load(componentPath, OVERRIDES);
  const output = renderToStaticMarkup(createElement(DirectorySeo, { path: "/vendors", lang: "en" }));
  const payload = output.match(/^<script type="application\/ld\+json">(.*)<\/script>$/s)?.[1];
  assert.ok(payload, "expected one JSON-LD script");
  assert.doesNotMatch(payload, /[<>&]/);
  const [page] = JSON.parse(payload)["@graph"];
  assert.equal(page.name, fixtures.title);
  assert.equal(page.description, fixtures.description);
  assert.equal(new URL(page.url).pathname, "/en/vendors");
});

test("a new @/lib import in the component loads with no harness entry", () => {
  // The regression this file exists for: the component's real imports resolve
  // from the app's own paths, so adding one more @/lib import cannot turn a
  // correct patch into "Cannot find module".
  const original = readFileSync(componentFile, "utf8");
  const probe =
    'import { firstName } from "@/lib/names";\n' +
    'export const probeFirstName = firstName("Ada Lovelace");\n';
  const render = (source) => {
    const exports = evaluate(componentFile, OVERRIDES, source);
    return {
      probeFirstName: exports.probeFirstName,
      markup: renderToStaticMarkup(createElement(exports.default, { path: "/vendors", lang: "en" })),
    };
  };
  const plain = render(original);
  const injected = render(probe + original);
  assert.equal(injected.probeFirstName, "Ada", "the added import must load the real module");
  assert.equal(injected.markup, plain.markup, "the added import must not change what the component emits");
});

test("every @/ import in the component resolves through the app's paths", () => {
  const specifiers = importSpecifiers(componentFile);
  assert.ok(specifiers.length > 0, "expected the component to import something");
  const unresolved = specifiers.filter(
    (specifier) => specifier.startsWith("@/") && !resolveSpecifier(specifier, dirname(componentFile)),
  );
  assert.deepEqual(
    unresolved,
    [],
    `The directory-schema harness cannot resolve ${unresolved.join(", ")}. That is the harness, not the patch: ` +
      `it resolves @/ through tsconfig.json "paths" and src/, so a specifier missing here is either a module that ` +
      `does not exist or one the harness cannot load. Fix the harness before re-cutting anything.`,
  );
});

test("an import the harness cannot resolve fails as a stale harness, naming the module", () => {
  assert.throws(
    () => loadDependency("@/lib/not-a-real-module", componentFile),
    (error) => {
      assert.match(error.message, /"@\/lib\/not-a-real-module"/, "the message must name the module");
      assert.match(error.message, /harness, not the patch/, "the message must blame the harness");
      assert.match(error.message, /components\/DirectorySeo\.tsx/, "the message must name the importer");
      return true;
    },
  );
});
