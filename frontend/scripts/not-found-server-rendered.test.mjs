import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const read = (p) => fs.readFileSync(p, 'utf8');
const BOUNDARY = ['src/app/(telugu)/not-found.tsx', 'src/app/(english)/en/not-found.tsx'];

// FIRST ASSERTION, ABOUT THE FILE THAT CAUSED THE DEFECT. On 20 Dec 2026 all six 404
// families answered the right status and then served a body with no <h1> and the site's
// own title, correcting themselves only after hydration. The cause was this file:
// not-found.tsx was "use client" and picked its language with useLang(), so the boundary
// could not be rendered into the response and Next fell back to its HTTP-error shell.
// A guard that swept for missing <h1> tags would have had to run a browser to see it.
test('the 404 boundary is a server component', () => {
  for (const file of BOUNDARY) {
    const src = read(file);
    assert.ok(!/^\s*["']use client["']\s*;?/m.test(src), `${file} must not be a client component`);
    assert.ok(!/\buseLang\b|\buseEffect\b|document\.title/.test(src), `${file} must not read the language at runtime or set the title in an effect`);
  }
});

test('the panel it renders takes its language as a prop and renders the h1', () => {
  const src = read('src/components/NotFoundPanel.tsx');
  assert.ok(!/^\s*["']use client["']/m.test(src), 'the 404 panel must render on the server');
  assert.match(src, /<h1/, 'the 404 panel must render its own h1');
  assert.match(src, /lang: "te" \| "en"/, 'the panel takes its language as a prop, not from a runtime hook');
});

test('each locale renders the panel in its own language', () => {
  assert.match(read(BOUNDARY[0]), /<NotFoundPanel lang="te" \/>/);
  assert.match(read(BOUNDARY[1]), /<NotFoundPanel lang="en" \/>/);
});

test('every 404-capable segment declares a not-found title of its own', () => {
  const segments = [
    'src/app/(telugu)/org/[slug]/layout.tsx',
    'src/app/(telugu)/p/[slug]/layout.tsx',
    'src/app/(telugu)/castes/[slug]/layout.tsx',
    'src/app/(english)/en/org/[slug]/layout.tsx',
    'src/app/(english)/en/p/[slug]/layout.tsx',
    'src/app/(english)/en/castes/[slug]/layout.tsx',
  ];
  for (const file of segments) {
    const src = read(file);
    assert.match(src, /canonical:\s*null/, `${file} must drop the canonical on a 404`);
    assert.ok(/పేజీ కనబడలేదు|Page not found/.test(src), `${file} must name the failure rather than the site`);
  }
});

// The /castes family is answered the way the catch-all already is: the proxy sets the
// status because parseSlug is a pure function over the slug grammar, and the page renders
// the panel so the document has its own <h1> and title. Throwing notFound() there serves
// Next's bare error document instead, which is the defect this replaces.
test('a caste slug that is not a caste page is decided by the proxy, not by a throw', () => {
  const proxy = read('src/proxy.ts');
  assert.match(proxy, /casteRouteMissing/, 'the proxy must use the shared community-route decision');
  // The one-segment rule lives with the decision now, and a second copy of it in the proxy
  // is how the two answers drift apart.
  const helper = read('src/lib/caste-route-404.ts');
  assert.match(helper, /castes\\\/\(\[\^\/\]\+\)/, 'the rule must match exactly one segment, so pagination is untouched');
  const te = read('src/app/(telugu)/castes/[slug]/page.tsx').split('\n').filter((line) => !line.trim().startsWith('//')).join('\n');
  assert.ok(!/notFound\(\)/.test(te), 'the castes page must render the panel; a throw serves the bare error document');
  assert.match(te, /<NotFoundPanel lang="te" \/>/);
  const en = read('src/app/(english)/en/castes/[slug]/page.tsx');
  assert.match(en, /<NotFoundPanel lang="en" \/>/, 'the English route must not answer a missing slug in Telugu');
});

// An English URL must not answer with a Telugu panel. This is the same shape as the
// /en/castes fix: a route that re-exported its Telugu twin, invisible until the English
// URL is loaded. The catch-all is the page a lost visitor lands on.
test('the English catch-all renders the English panel', () => {
  const page = read('src/app/(english)/en/[...missing]/page.tsx');
  assert.ok(!/export \{default\} from "@\/app\/\(telugu\)/.test(page), 'the English catch-all must not re-export the Telugu panel');
  assert.match(page, /<NotFoundPanel lang="en" \/>/);
  const te = read('src/app/(telugu)/[...missing]/page.tsx');
  assert.match(te, /MissingPage/, 'the Telugu catch-all keeps the Telugu panel');
});
