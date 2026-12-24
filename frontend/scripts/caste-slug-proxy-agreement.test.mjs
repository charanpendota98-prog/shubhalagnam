/**
 * The proxy's 404 for an unknown community slug must agree with the catalogue, over the
 * WHOLE catalogue, in both directions.
 *
 * The caste slug space is static local data and parseSlug() already decides it. The risk
 * this test exists for is drift: a second implementation of "is this a valid community
 * page" - its own regex, its own idea of a caste - that agrees with parseSlug on the three
 * examples anyone typed and disagrees somewhere in the other nine hundred. One side starts
 * 404ing a slug the catalogue lists, or passes one it does not have, and nothing notices.
 *
 * So the table is GENERATED from the data rather than written by hand: every slug the
 * catalogue produces, and a variant of each that the catalogue rejects.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import ts from 'typescript';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const SEARCH = ['src/lib/seo-pages.ts', 'src/lib/caste-route-404.ts'];
const nodeRequire = createRequire(import.meta.url);
const cache = new Map();

function loadTs(file) {
  if (cache.has(file)) return cache.get(file);
  const code = ts.transpileModule(fs.readFileSync(file, 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, esModuleInterop: true, target: ts.ScriptTarget.ES2020 },
  }).outputText;
  const mod = { exports: {} };
  cache.set(file, mod.exports);
  vm.runInNewContext(code, {
    module: mod,
    exports: mod.exports,
    require: (id) => {
      // Plain .mjs modules (lib/public-slugs.mjs) load directly; only .ts goes through the
      // transpiler. Node 22 can require() an ES module, so no async loader is needed here.
      if (id.endsWith('.mjs')) return nodeRequire(fileURLToPath(new URL('../src/lib/' + id.replace(/^\.\//, ''), import.meta.url)));
      if (id === './seo-pages') return loadTs('src/lib/seo-pages.ts');
      if (id.startsWith('./')) return loadTs('src/lib/' + id.slice(2) + '.ts');
      return require(id);
    },
  });
  cache.set(file, mod.exports);
  return mod.exports;
}

const seo = loadTs('src/lib/seo-pages.ts');
const { casteRouteMissing } = loadTs('src/lib/caste-route-404.ts');

const catalogue = [...seo.allSeoSlugs(), ...seo.districtSeoSlugs(10000)];
assert.ok(catalogue.length > 400, `the catalogue must be the real one, got ${catalogue.length} slugs`);

test('every slug the catalogue produces is a community page the proxy lets through', () => {
  const rejected = catalogue.filter((slug) => seo.parseSlug(slug) === null);
  assert.deepEqual(rejected, [], 'the catalogue must only produce slugs parseSlug accepts');
  const blocked = catalogue.filter((slug) => casteRouteMissing('/castes/' + slug) || casteRouteMissing('/en/castes/' + slug));
  assert.deepEqual(blocked, [], 'the proxy must not 404 a slug the catalogue lists, in either locale');
});

test('every slug the catalogue rejects is a 404 the proxy answers, in both locales', () => {
  // Generated from the catalogue, not typed: strip the role token, then corrupt the caste
  // key and the district. Each variant is rejected by parseSlug first, so the test proves
  // the proxy follows the catalogue rather than the other way round.
  const variants = [];
  for (const slug of catalogue) {
    const parts = slug.split('-');
    const roleIdx = parts.findIndex((p) => p === 'bride' || p === 'groom');
    variants.push(parts.filter((_, i) => i !== roleIdx).join('-'));                 // no role token
    variants.push(['no-such-caste', ...parts.slice(roleIdx)].join('-'));            // unknown caste
    variants.push([...parts, 'no-such-district'].join('-'));                        // unknown district
  }
  const rejected = variants.filter((v) => v && seo.parseSlug(v) === null);
  assert.ok(rejected.length > 500, `the variants must actually be rejected, got ${rejected.length}`);
  const passed = rejected.filter((v) => !casteRouteMissing('/castes/' + v) || !casteRouteMissing('/en/castes/' + v));
  assert.deepEqual(passed.slice(0, 5), [], 'a slug the catalogue rejects must answer 404 in both locales');
});

test('pagination and other routes are not community pages', () => {
  for (const path of ['/castes/p/2', '/en/castes/p/2', '/castes', '/en/castes', '/channels/p/3', '/']) {
    assert.equal(casteRouteMissing(path), false, path + ' must not be treated as a missing community page');
  }
});

test('the proxy calls the one helper rather than re-implementing the rule', () => {
  const proxy = fs.readFileSync('src/proxy.ts', 'utf8').split('\n')
    .filter((line) => !line.trim().startsWith('//') && !line.trim().startsWith('*') && !line.trim().startsWith('/*'))
    .join('\n');
  assert.match(proxy, /casteRouteMissing/, 'the proxy must use the shared decision');
  assert.ok(!/parseSlug/.test(proxy), 'a second parseSlug call site in the proxy is how the two answers drift apart');
  const helper = fs.readFileSync('src/lib/caste-route-404.ts', 'utf8');
  assert.match(helper, /import \{ parseSlug \} from "\.\/seo-pages"/, 'the helper must decide with the catalogue, not beside it');
});
