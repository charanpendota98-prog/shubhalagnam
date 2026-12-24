/**
 * A community whose public slug was renamed must move as ONE thing: the page it is built
 * at, the slug the sitemap lists, the canonical and hreflang it declares, the link the
 * member's "your community" button produces, and the redirect the old address answers.
 *
 * The failure this guards against is a half-landed rename: pages published at the new slug
 * while the sitemap still lists the old one, or an old URL that answers 200 with a canonical
 * pointing at a redirect, or a member link that goes through a redirect on every click. Any
 * one of those is worse than the mismatch the rename fixes, because it is a new inconsistency
 * on 100 live URLs. So every assertion here reads the same map the code reads, over the whole
 * catalogue rather than one example.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import ts from 'typescript';

const nodeRequire = createRequire(import.meta.url);
const cache = new Map();

/** Load a TS module of src/lib in a vm, resolving its relative imports the same way. */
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
    process,
    console,
    require: (id) => {
      if (id.endsWith('.mjs')) return nodeRequire(fileURLToPath(new URL('../src/lib/' + id.replace(/^\.\//, ''), import.meta.url)));
      if (id.startsWith('./')) return loadTs('src/lib/' + id.slice(2) + '.ts');
      return nodeRequire(id);
    },
  });
  cache.set(file, mod.exports);
  return mod.exports;
}

const seo = loadTs('src/lib/seo-pages.ts');
const casteMeta = loadTs('src/lib/caste-metadata.ts');
const site = loadTs('src/lib/site-config.ts');
const slugs = nodeRequire(fileURLToPath(new URL('../src/lib/public-slugs.mjs', import.meta.url)));

const RENAMES = slugs.renamedSlugs();
const SITE = site.SITE_CONFIG.siteUrl;
const catalogue = [...seo.allSeoSlugs(), ...seo.districtSeoSlugs(10000)];

test('the rename table is real data, not an empty loop', () => {
  assert.ok(RENAMES.length > 0, 'public-slugs.mjs must list at least the yadava_goud rename');
  assert.ok(catalogue.length > 400, `the catalogue must be the real one, got ${catalogue.length}`);
});

test('every renamed community is built at its new slug, and the catalogue never emits the old one', () => {
  for (const { key, from, to } of RENAMES) {
    assert.equal(seo.buildSlug(key, 'bride'), `${to}-bride`, `${key} bride page slug`);
    assert.equal(seo.buildSlug(key, 'groom'), `${to}-groom`, `${key} groom page slug`);
    assert.equal(seo.buildSlug(key, 'bride', 'hyderabad'), `${to}-bride-hyderabad`, `${key} district slug`);
    const stale = catalogue.filter((slug) => slug === `${from}-bride` || slug.startsWith(`${from}-`));
    assert.deepEqual(stale, [], `the catalogue still lists ${from}: ${stale.slice(0, 3).join(', ')}`);
  }
});

test('the sitemap is built from that catalogue, so it lists the new slug too', () => {
  const sitemap = fs.readFileSync('src/app/sitemap.ts', 'utf8');
  assert.match(sitemap, /allSeoSlugs\(\)/, 'the sitemap must keep listing the catalogue slugs');
  assert.match(sitemap, /districtSeoSlugs\(/, 'the sitemap must keep listing the district slugs');
  assert.doesNotMatch(sitemap, /yadava_goud/, 'the sitemap must not name the old slug itself');
  for (const { to } of RENAMES) {
    assert.ok(seo.allSeoSlugs().includes(`${to}-bride`), `${to}-bride must be in the sitemap's slug list`);
  }
});

test('the old slug still resolves to the same community, so a missed redirect renders rather than 404s', () => {
  for (const { key, from, to } of RENAMES) {
    for (const suffix of ['-bride', '-groom', '-bride-hyderabad']) {
      const next = seo.parseSlug(`${to}${suffix}`);
      const old = seo.parseSlug(`${from}${suffix}`);
      assert.ok(next && old, `${from}${suffix} and ${to}${suffix} must both parse`);
      assert.equal(next.caste.key, key, `${to}${suffix} must resolve to ${key}`);
      assert.equal(old.caste.key, key, `${from}${suffix} must still resolve to ${key}`);
    }
  }
});

test('canonical and hreflang declare the new slug in both locales, whichever address was requested', () => {
  for (const { from, to } of RENAMES) {
    for (const requested of [to, from]) {
      const te = casteMeta.buildCasteMetadata(`${requested}-bride`, 'te');
      const en = casteMeta.buildCasteMetadata(`${requested}-bride`, 'en');
      assert.equal(te.alternates.canonical, `${SITE}/castes/${to}-bride`, `te canonical for /${requested}-bride`);
      assert.equal(en.alternates.canonical, `${SITE}/en/castes/${to}-bride`, `en canonical for /${requested}-bride`);
      for (const meta of [te, en]) {
        assert.equal(meta.alternates.languages['te-IN'], `/castes/${to}-bride`, 'te-IN hreflang');
        assert.equal(meta.alternates.languages['en-IN'], `/en/castes/${to}-bride`, 'en-IN hreflang');
        assert.equal(meta.alternates.languages['x-default'], `/castes/${to}-bride`, 'x-default hreflang');
      }
      const district = casteMeta.buildCasteMetadata(`${requested}-bride-hyderabad`, 'te');
      assert.equal(district.alternates.canonical, `${SITE}/castes/${to}-bride-hyderabad`, 'district canonical');
    }
  }
});

test('next.config answers a 301 from every old address, in both locales, carrying role and district', async () => {
  const { default: config } = await import('../next.config.mjs');
  const rules = await config.redirects();
  for (const { from, to } of RENAMES) {
    for (const prefix of ['', '/en']) {
      const rule = rules.find((r) => r.source === `${prefix}/castes/${from}-:rest`);
      assert.ok(rule, `no redirect rule for ${prefix}/castes/${from}-…`);
      assert.equal(rule.statusCode, 301, `${rule.source} must be a 301, not ${rule.statusCode ?? rule.permanent}`);
      assert.equal(rule.destination, `${prefix}/castes/${to}-:rest`, `${rule.source} must land on the new slug`);
      assert.equal(rule.permanent, undefined, 'statusCode and permanent must not be combined');
    }
  }
});

test('the member-facing community link uses the published slug, not the channel key', () => {
  const hub = nodeRequire(fileURLToPath(new URL('../src/lib/community-hub.mjs', import.meta.url)));
  const hubs = [{ key: 'yadava_goud', name: 'Yadava • Golla' }];
  const result = hub.communityHubPath({ community: 'Yadava', gender: 'Bride', hubs });
  assert.equal(result.hubKey, 'yadava_goud', 'the hub key stays the registry key');
  assert.equal(result.href, '/castes/yadava_golla-bride', 'the link must be the published address');
});
