import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const read = (p) => fs.readFileSync(new URL('../src/' + p, import.meta.url), 'utf8');

/**
 * The directories were single documents: /channels measured 29,970px on a phone,
 * about thirty five screens, because all 85 entries rendered at once. Paging is
 * the fix, and a crawler only benefits if every page has its own address, its own
 * self-canonical and plain anchors between neighbours.
 */
test('page one is the bare route and later pages are path segments', () => {
  const s = read('lib/pagination.ts');
  assert.match(s, /return page <= 1 \? base : `\$\{base\}\/p\/\$\{page\}`/, 'page one must not be duplicated at /p/1');
  assert.match(s, /DIRECTORY_PAGE_SIZE = 16/);
});

test('the numbered route is self-canonical and does not canonicalise to page one', () => {
  const te = read('app/(telugu)/channels/p/[n]/page.tsx');
  assert.match(te, /canonical: path/, 'each page points at itself');
  assert.doesNotMatch(te, /canonical: "\/channels"/, 'a paginated page must not canonicalise to the hub');
  assert.match(te, /generateStaticParams/);
  assert.match(te, /notFound\(\)/, 'an out-of-range page answers 404 rather than rendering page one');
});

test('page titles are derived from the one hub string', () => {
  const hub = read('app/(telugu)/channels/page.tsx');
  assert.match(hub, /getLocalizedPageMetadata\("\/channels"/, 'the hub title is the single source');
  assert.match(hub, /\.split\(" \| "\)\[0\]/, 'the brand is not doubled by the layout template');
  const te = read('app/(telugu)/channels/p/[n]/page.tsx');
  assert.match(te, /channelsPageTitle\(page, "te"\)/);
});

test('the paginated URLs are in the sitemap', () => {
  const s = read('app/sitemap.ts');
  /* One helper builds every page address, so each directory only names itself. */
  assert.match(s, /const series = \(base: string, total: number\)/);
  assert.match(s, /pageHref\(base, n\)/);
  for (const base of ['/channels', '/districts', '/castes']) {
    assert.ok(s.includes(`series("${base}"`), `${base} pages are listed in the sitemap`);
  }
  assert.match(s, /\.\.\.paginated/);
});

test('the route table knows the new addresses, or the proxy answers 404', () => {
  const routes = JSON.parse(fs.readFileSync(new URL('../src/lib/locale-routes.json', import.meta.url), 'utf8'));
  assert.ok(routes.includes('/channels/p/[n]'), 'without this the middleware serves every paginated URL as 404');
});
