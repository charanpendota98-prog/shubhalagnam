/**
 * Detect imported UI components that have no JSX render site.
 * Dated exceptions are explicit and expire for review.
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
const sourceText = new Map(SOURCE_FILES.map((file) => [file, fs.readFileSync(file, "utf8")]));

function resolveSourceModules(importer, specifier, sources) {
  let base;
  if (specifier.startsWith("@/")) {
    base = path.resolve(SRC, specifier.slice(2));
  } else if (specifier.startsWith(".")) {
    base = path.resolve(path.dirname(importer), specifier);
  } else {
    return [];
  }

  const candidates = [
    base,
    ...[".tsx", ".ts", ".mjs", ".jsx", ".js"].map((extension) => `${base}${extension}`),
    ...["index.tsx", "index.ts", "index.mjs", "index.jsx", "index.js"].map((name) => path.join(base, name)),
  ];
  return [...new Set(candidates.filter((candidate) => sources.has(candidate)))];
}

function parseImportBindings(clause) {
  const bindings = [];
  const defaultImport = clause.match(/^\s*([A-Za-z_$][\w$]*)\s*(?=,|$)/);
  if (defaultImport) bindings.push({ imported: "default", local: defaultImport[1] });

  const namespaceImport = clause.match(/\*\s+as\s+([A-Za-z_$][\w$]*)/);
  if (namespaceImport) bindings.push({ imported: "*", local: namespaceImport[1] });

  const namedImport = clause.match(/\{([\s\S]*?)\}/);
  if (namedImport) {
    for (const entry of namedImport[1].split(",")) {
      const item = entry.trim().replace(/^type\s+/, "");
      if (!item) continue;
      const [imported, local] = item.split(/\s+as\s+/).map((part) => part.trim());
      if (imported) bindings.push({ imported, local: local || imported });
    }
  }
  return bindings;
}

function parseImports(source) {
  const declarations = [];
  const pattern = /^[\t ]*import\s+(?!type\b)(?!["'`(])([\s\S]*?)\s+from\s+(["'])([^"']+)\2\s*;?/gm;
  for (const match of source.matchAll(pattern)) {
    declarations.push({ clause: match[1].trim(), specifier: match[3] });
  }
  const dynamicPattern = /\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*dynamic\(\s*\(\s*\)\s*=>\s*import\(\s*(["'])([^"']+)\2\s*\)/g;
  for (const match of source.matchAll(dynamicPattern)) {
    declarations.push({ clause: match[1], specifier: match[3] });
  }
  return declarations;
}

function parseExportSpecifiers(clause) {
  return clause.split(",").map((entry) => {
    const item = entry.trim().replace(/^type\s+/, "");
    const [imported, exported] = item.split(/\s+as\s+/).map((part) => part.trim());
    return { imported, exported: exported || imported };
  }).filter((entry) => entry.imported && entry.exported);
}

function sourceExportNames(file, sources) {
  const source = sources.get(file) || "";
  const names = new Set();
  if (/\bexport\s+default\b/.test(source)) names.add("default");
  for (const match of source.matchAll(/^[\t ]*export\s+(?:(?:async|declare)\s+)*(?:function|class|const|let|var|enum)\s+([A-Za-z_$][\w$]*)/gm)) {
    names.add(match[1]);
  }
  for (const match of source.matchAll(/^[\t ]*export\s*\{([^}]+)\}\s*(?:;|$)/gm)) {
    for (const entry of parseExportSpecifiers(match[1])) names.add(entry.exported);
  }
  return names;
}

function exportedBindingsFromComponent(moduleFile, componentFile, sources, seen = new Set()) {
  if (moduleFile === componentFile) return sourceExportNames(componentFile, sources);
  if (seen.has(moduleFile)) return new Set();
  seen.add(moduleFile);

  const source = sources.get(moduleFile) || "";
  const exports = new Set();
  const reexports = /^[\t ]*export\s*\{([\s\S]*?)\}\s*from\s*(["'])([^"']+)\2\s*;?/gm;
  for (const match of source.matchAll(reexports)) {
    const entries = parseExportSpecifiers(match[1]);
    for (const target of resolveSourceModules(moduleFile, match[3], sources)) {
      const childExports = exportedBindingsFromComponent(target, componentFile, sources, new Set(seen));
      for (const entry of entries) if (childExports.has(entry.imported)) exports.add(entry.exported);
    }
  }

  const starReexports = /^[\t ]*export\s*\*\s*from\s*(["'])([^"']+)\1\s*;?/gm;
  for (const match of source.matchAll(starReexports)) {
    for (const target of resolveSourceModules(moduleFile, match[2], sources)) {
      for (const name of exportedBindingsFromComponent(target, componentFile, sources, new Set(seen))) {
        if (name !== "default") exports.add(name);
      }
    }
  }
  return exports;
}

function stripNonCodeText(source) {
  return source
    .replace(/\/\*[\s\S]*?\*\//g, (comment) => comment.replace(/[^\n]/g, " "))
    .replace(/^[\t ]*\/\/.*$/gm, (comment) => comment.replace(/[^\n]/g, " "));
}

function hasJsxOpeningElement(source, binding) {
  const escaped = binding.split(".").map((part) => part.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("\\s*\\.\\s*");
  return new RegExp(`<\\s*${escaped}(?=[\\s/>])`).test(stripNonCodeText(source));
}

function componentHasRenderSite(componentFile, sources = sourceText) {
  for (const [consumer, source] of sources) {
    if (consumer === componentFile) continue;
    for (const declaration of parseImports(source)) {
      for (const moduleFile of resolveSourceModules(consumer, declaration.specifier, sources)) {
        const exported = exportedBindingsFromComponent(moduleFile, componentFile, sources);
        if (!exported.size) continue;
        for (const binding of parseImportBindings(declaration.clause)) {
          if (binding.imported === "*") {
            if ([...exported].some((name) => hasJsxOpeningElement(source, `${binding.local}.${name}`))) return true;
          } else if (exported.has(binding.imported) && hasJsxOpeningElement(source, binding.local)) {
            return true;
          }
        }
      }
    }
  }
  return false;
}

test("importing without rendering does not count as mounting a component", () => {
  const component = path.resolve(SRC, "components", "Widget.tsx");
  const consumer = path.resolve(SRC, "app", "consumer.tsx");
  const sources = new Map([
    [component, "export default function Widget() { return null; }"],
    [consumer, 'import Widget from "@/components/Widget";'],
  ]);
  assert.equal(componentHasRenderSite(component, sources), false);
});

test("an imported component with a JSX opening element counts as mounted", () => {
  const component = path.resolve(SRC, "components", "Widget.tsx");
  const consumer = path.resolve(SRC, "app", "consumer.tsx");
  const sources = new Map([
    [component, "export default function Widget() { return null; }"],
    [consumer, 'import Widget from "@/components/Widget"; export default () => <Widget />;'],
  ]);
  assert.equal(componentHasRenderSite(component, sources), true);
});

test("a bare component-name mention is not a render site", () => {
  const component = path.resolve(SRC, "components", "Widget.tsx");
  const consumer = path.resolve(SRC, "app", "consumer.tsx");
  const sources = new Map([
    [component, "export default function Widget() { return null; }"],
    [consumer, 'import Widget from "@/components/Widget"; const note = "Widget is used here";'],
  ]);
  assert.equal(componentHasRenderSite(component, sources), false);
});

test("an aliased default import counts when its local binding is rendered", () => {
  const component = path.resolve(SRC, "components", "Widget.tsx");
  const consumer = path.resolve(SRC, "app", "consumer.tsx");
  const sources = new Map([
    [component, "export default function Widget() { return null; }"],
    [consumer, 'import ReviewCard from "@/components/Widget"; export default () => <ReviewCard />;'],
  ]);
  assert.equal(componentHasRenderSite(component, sources), true);
});

function componentCoverageProblems(components, hasRenderSite, exceptions, today) {
  const problems = [];
  if (!Array.isArray(exceptions)) return ["component coverage exceptions must be an array"];

  const componentPaths = new Set(components);
  const byPath = new Map();
  for (const entry of exceptions) {
    if (!entry || typeof entry.path !== "string" || !entry.path || typeof entry.reason !== "string" || !entry.reason.trim() || /[\r\n]/.test(entry.reason) || !/^\d{4}-\d{2}-\d{2}$/.test(entry.reviewDate)) {
      problems.push("each exception needs a component path, one-line reason, and YYYY-MM-DD review date");
      continue;
    }
    const file = path.resolve(ROOT, entry.path);
    const componentRoot = `${path.join(SRC, "components")}${path.sep}`;
    if (!file.startsWith(componentRoot) || !componentPaths.has(file)) {
      problems.push(`${entry.path}: exception refers to a missing component file`);
      continue;
    }
    const parsedReviewDate = new Date(`${entry.reviewDate}T00:00:00Z`);
    if (Number.isNaN(parsedReviewDate.getTime()) || parsedReviewDate.toISOString().slice(0, 10) !== entry.reviewDate) {
      problems.push(`${entry.path}: invalid review date ${entry.reviewDate}`);
      continue;
    }
    if (byPath.has(entry.path)) problems.push(`${entry.path}: duplicate component exception`);
    byPath.set(entry.path, entry);
    if (hasRenderSite(file)) problems.push(`${entry.path}: component is rendered now; remove its exception`);
    if (today > entry.reviewDate) problems.push(`${entry.path}: review date ${entry.reviewDate} has passed`);
  }

  for (const file of components) {
    if (hasRenderSite(file)) continue;
    const relative = path.relative(ROOT, file).split(path.sep).join("/");
    if (!byPath.has(relative)) problems.push(`${relative}: imported component has no JSX render site and no dated exception`);
  }
  return problems;
}

test("a new imported but unrendered component fails without an exception", () => {
  const component = path.resolve(SRC, "components", "Widget.tsx");
  const problems = componentCoverageProblems([component], () => false, [], "2026-12-16");
  assert.equal(problems.length, 1);
  assert.match(problems[0], /no JSX render site and no dated exception/);
});

test("an unrendered component exception passes through its review date", () => {
  const component = path.resolve(SRC, "components", "Widget.tsx");
  const exceptions = [{ path: "src/components/Widget.tsx", reason: "Temporary reviewed baseline for an unwired feature.", reviewDate: "2027-01-15" }];
  assert.deepEqual(componentCoverageProblems([component], () => false, exceptions, "2027-01-15"), []);
});

test("an unrendered component fails after its exception review date", () => {
  const component = path.resolve(SRC, "components", "Widget.tsx");
  const exceptions = [{ path: "src/components/Widget.tsx", reason: "Temporary reviewed baseline for an unwired feature.", reviewDate: "2027-01-15" }];
  const problems = componentCoverageProblems([component], () => false, exceptions, "2027-01-16");
  assert.ok(problems.some((problem) => /review date 2027-01-15 has passed/.test(problem)));
});

test("an exception fails if its component file has disappeared", () => {
  const exceptions = [{ path: "src/components/Widget.tsx", reason: "Temporary reviewed baseline for an unwired feature.", reviewDate: "2027-01-15" }];
  const problems = componentCoverageProblems([], () => false, exceptions, "2026-12-16");
  assert.ok(problems.some((problem) => /exception refers to a missing component file/.test(problem)));
});

test("every component has an imported JSX render site or a dated exception — no dead UI", () => {
  const components = SOURCE_FILES.filter((file) =>
    file.startsWith(path.join(SRC, "components")) && !/^index\.(?:tsx|ts|mjs)$/.test(path.basename(file)),
  );
  assert.ok(components.length > 40, `expected the component library, found ${components.length}`);
  const exceptions = JSON.parse(fs.readFileSync(path.join(ROOT, "scripts", "component-coverage-exceptions.json"), "utf8"));
  const today = new Date().toISOString().slice(0, 10);
  const problems = componentCoverageProblems(components, componentHasRenderSite, exceptions, today);
  assert.deepEqual(problems, [], `component coverage failed:\n${problems.join("\n")}`);
});
