import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import test from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import ts from "typescript";

const requireFromHere = createRequire(import.meta.url);
const fixtures = { title: 'Directory </script> "quoted" & <example>', description: 'A & B' };

function load(path, dependencies) {
  const text = readFileSync(new URL(`../src/${path}`, import.meta.url), "utf8");
  const { outputText } = ts.transpileModule(text, {
    fileName: path, compilerOptions: { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX },
  });
  const module = { exports: {} };
  const localRequire = key => dependencies[key] ?? requireFromHere(key);
  new Function("require", "module", "exports", outputText)(localRequire, module, module.exports);
  return module.exports;
}

test("directory route emits one script with escaped text that round-trips as JSON", () => {
  const serializer = load("lib/safe-json-ld.ts", {});
  const schema = load("lib/directory-schema.ts", { "./safe-json-ld": serializer });
  const { default: DirectorySeo } = load("components/DirectorySeo.tsx", {
    "@/lib/directory-schema": schema,
    "@/lib/safe-json-ld": serializer,
    "@/lib/locale-path": { localeHref: (path, lang) => lang === "en" ? `/en${path}` : path },
    "@/lib/metadata-i18n": { getLocalizedPageMetadata: () => fixtures },
    "@/lib/seo-pages": {},
  });
  const output = renderToStaticMarkup(createElement(DirectorySeo, { path: "/vendors", lang: "en" }));
  const payload = output.match(/^<script type="application\/ld\+json">(.*)<\/script>$/s)?.[1];
  assert.ok(payload, "expected one JSON-LD script");
  assert.doesNotMatch(payload, /[<>&]/);
  const [page] = JSON.parse(payload)["@graph"];
  assert.equal(page.name, fixtures.title);
  assert.equal(page.description, fixtures.description);
  assert.equal(new URL(page.url).pathname, "/en/vendors");
});
