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

/* DirectorySeo reads the vendor count to decide whether /vendors describes a directory
   with listings or an empty one, so the harness has to supply both: the module in the
   dependency map, and the copy that module selects. Stubbing the count but not the copy
   would leave the test green while proving nothing about the branch it exists for. */
const emptyFixtures = { title: 'No listings "yet" & more', description: 'Nothing </script> listed' };

function loadSeo(count) {
  const serializer = load("lib/safe-json-ld.ts", {});
  const schema = load("lib/directory-schema.ts", { "./safe-json-ld": serializer });
  return load("components/DirectorySeo.tsx", {
    "@/lib/directory-schema": schema,
    "@/lib/safe-json-ld": serializer,
    "@/lib/locale-path": { localeHref: (path, lang) => lang === "en" ? `/en${path}` : path },
    "@/lib/metadata-i18n": {
      getLocalizedPageMetadata: (path) => (path === "/vendors/empty" ? emptyFixtures : fixtures),
    },
    "@/lib/seo-pages": {},
    "@/lib/vendor-count": { vendorListingCount: async () => count },
  }).default;
}

test("directory route emits one script with escaped text that round-trips as JSON", async () => {
  const DirectorySeo = loadSeo(1);
  const output = renderToStaticMarkup(await DirectorySeo({ path: "/vendors", lang: "en" }));
  const payload = output.match(/^<script type="application\/ld\+json">(.*)<\/script>$/s)?.[1];
  assert.ok(payload, "expected one JSON-LD script");
  assert.doesNotMatch(payload, /[<>&]/);
  const [page] = JSON.parse(payload)["@graph"];
  assert.equal(page.name, fixtures.title);
  assert.equal(page.description, fixtures.description);
  assert.equal(new URL(page.url).pathname, "/en/vendors");

  /* The count decides which copy the structured data carries: one listing describes the
     directory, zero describes the page as a place to be listed. */
  const emptySeo = loadSeo(0);
  const emptyOutput = renderToStaticMarkup(await emptySeo({ path: "/vendors", lang: "en" }));
  const emptyPayload = emptyOutput.match(/^<script type="application\/ld\+json">(.*)<\/script>$/s)?.[1];
  const [emptyPage] = JSON.parse(emptyPayload)["@graph"];
  assert.equal(emptyPage.name, emptyFixtures.title);
  assert.equal(emptyPage.description, emptyFixtures.description);
});
