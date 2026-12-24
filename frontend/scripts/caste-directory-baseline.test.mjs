/**
 * The /castes directory as it renders today, pinned as a file.
 *
 * The directory is not a table: it is a projection of the channel registry
 * (seo-pages.ts casteKeysInOrder over ALL_CHANNELS tier L3_CASTE), so a change to a
 * channel's title, its key, its tier or the order it appears in moves the public
 * directory. The per-religion work is about to touch how that record list is sourced,
 * and its acceptance is "the Hindu branch is unchanged". A claim is not a measurement,
 * so this file holds the measurement: the 38 communities, their display names, their
 * 76 community URLs and the page count, exactly as they are now. Every later step runs
 * against it, and the first one that moves a key, a name, a slug or a page fails here.
 *
 * Regenerating the fixture is the way to accept a change deliberately; it is never the
 * way to make this test pass.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import ts from 'typescript';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const nodeRequire = createRequire(import.meta.url);
const cache = new Map();

/* Same loader as scripts/caste-slug-proxy-agreement.test.mjs: the module graph below
   src/lib is TypeScript with extensionless imports, which Node cannot resolve on its
   own, and a second reading of the data here would be a second answer. */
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
      if (id.endsWith('.mjs')) return nodeRequire(fileURLToPath(new URL('../src/lib/' + id.replace(/^\.\//, ''), import.meta.url)));
      if (id.startsWith('./')) return loadTs('src/lib/' + id.slice(2) + (id.endsWith('.ts') ? '' : '.ts'));
      return require(id);
    },
  });
  cache.set(file, mod.exports);
  return mod.exports;
}

const seo = loadTs('src/lib/seo-pages.ts');
const paging = loadTs('src/lib/pagination.ts');
const baseline = JSON.parse(fs.readFileSync('scripts/fixtures/caste-directory-baseline.json', 'utf8'));

test('the fixture is the directory, not a sample of it', () => {
  assert.equal(baseline.communities.length, 38, 'the pinned directory is 38 communities');
  assert.equal(baseline.slugs.length, 76, 'and 76 community URLs, bride and groom for each');
  assert.equal(new Set(baseline.communities.map((c) => c.key)).size, 38, 'no community appears twice');
});

test('the directory still holds the same communities, in the same order', () => {
  // The module is loaded in its own realm, so its arrays are not this realm's arrays:
  // a plain deepEqual would fail on the prototype rather than on the data.
  const now = JSON.parse(JSON.stringify(seo.CASTES.map((c) => ({ key: c.key, name: c.name }))));
  assert.deepEqual(now, baseline.communities,
    'a community was added, removed, renamed or reordered. If that is intended, regenerate the fixture in the same commit and say why in the message');
});

test('the directory still mints the same community URLs', () => {
  assert.deepEqual(JSON.parse(JSON.stringify(seo.allSeoSlugs())), baseline.slugs, 'the community URL set moved');
});

test('the directory still pages into the same number of pages', () => {
  assert.equal(paging.paginate(seo.CASTES, 1, paging.CASTES_PAGE_SIZE).totalPages, baseline.directoryPages,
    'the directory page series moved, so /castes/p/2..n changed shape');
});

test('every record carries a religion, and the Hindu branch is still all 38', () => {
  const records = JSON.parse(JSON.stringify(seo.CASTES.map((c) => ({ key: c.key, religion: c.religion }))));
  const missing = records.filter((r) => !r.religion);
  assert.deepEqual(missing, [], 'a record without a religion cannot be placed in a religion-keyed directory');
  const hindu = records.filter((r) => r.religion === 'Hindu');
  assert.equal(hindu.length, baseline.communities.length,
    'the Hindu branch is 38 records today; a change here means the Hindu set moved, not that another tradition arrived');
});

test('the sitemap still takes its community URLs from this directory', () => {
  const sitemap = fs.readFileSync('src/app/sitemap.ts', 'utf8');
  assert.match(sitemap, /const hubSlugs = allSeoSlugs\(\)/,
    'the sitemap must enumerate the directory rather than a list of its own');
  assert.match(sitemap, /hubSlugs\.filter\(hubListed\)/,
    'and it must still keep only the pages that have a listing');
});
