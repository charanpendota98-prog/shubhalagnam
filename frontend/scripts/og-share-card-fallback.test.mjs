import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const page = fs.readFileSync(new URL('../src/app/(telugu)/search/[id]/page.tsx', import.meta.url), 'utf8');
const siteCard = new URL('../public/og-image.png', import.meta.url);

// A share card is fetched by a crawler that expects an image. Two ways this breaks,
// both seen on the live site on 19 Dec 2026:
//  - the metadata declares /api/og/profile/<id>.png for an id that is not an approved
//    profile, so the preview resolves to a 404 instead of a card;
//  - the not-found response carries the generic card in its rendered head and the
//    profile route in its streamed metadata payload, so one response declares the same
//    fact two different ways and only the head happens to be right.
// The route is correct only when the image it declares depends on whether the profile
// was actually available to this request.

test('the profile share card is declared only for a profile that was found', () => {
  const declaration = page.match(/const ogImage\s*=\s*([\s\S]*?);\n/);
  assert.ok(declaration, 'no ogImage declaration found in the profile page');
  const expression = declaration[1];
  assert.match(expression, /api\/og\/profile/,
    'the profile share card URL disappeared from the metadata');
  assert.match(expression, /og-image\.png/,
    'the profile page no longer falls back to the site card, so a missing profile declares a URL that 404s');
  assert.match(expression, /^\s*p\s*\?/,
    'the share card URL is not conditional on the fetched profile, so a missing profile declares the profile route');
});

test('the site card the fallback points at exists', () => {
  assert.ok(fs.existsSync(siteCard), 'public/og-image.png is missing, so the fallback 404s too');
  assert.ok(fs.statSync(siteCard).size > 1000, 'public/og-image.png is empty');
});

test('no other declaration in the page overrides the share card', () => {
  const declarations = page.match(/ogImage/g) || [];
  assert.equal(declarations.length, 3,
    'ogImage is referenced a different number of times than expected (declaration, openGraph, twitter) - check every og:image declaration agrees');
});
