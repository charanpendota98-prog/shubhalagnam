/**
 * The /vendors package cards must speak the page's language.
 *
 * Found on ba9a4b5e, signed out, both widths: every package card on the Telugu /vendors page had
 * an English title ("One-day Promo Share Kit", "Basic Listing", "Status Share Kit", "Spotlight
 * (7 days)", "Standard Listing", "Premium Placement") above Telugu features. The Telugu name was
 * already in the data for all six packages - the page rendered p.name and never read p.telugu.
 *
 * Two assertions, because either alone is not a guard:
 *   1. the DATA carries a Telugu name for every package, so the render has something to show;
 *   2. the RENDER reads it on the Telugu page, so the data reaches the visitor.
 *
 * This is a source-level guard. It cannot see the served page; the evidence for that is the
 * rendered titles and the screenshots recorded with the patch.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

const ROOT = path.resolve(import.meta.dirname, '..');
const BACKEND = path.resolve(ROOT, '..', 'backend', 'vendors.py');
const PAGE = path.join(ROOT, 'src', 'app', '(telugu)', 'vendors', 'page-client.tsx');
const TELUGU = /[\u0C00-\u0C7F]/;

test('every vendor package carries a Telugu name', () => {
  const src = fs.readFileSync(BACKEND, 'utf8');
  // The plan packages only: the add-on list further down has no Telugu names yet, and that is a
  // separate finding with its own patch, not something this guard should fail on.
  const plans = src.slice(src.indexOf('PACKAGES: List[Dict] = ['), src.indexOf('ADDONS_VENDOR'));
  const blocks = plans.split(/\n\s*\{\s*\n?\s*"code":\s*"V_/).slice(1);
  assert.ok(blocks.length >= 6, `expected at least 6 package records, found ${blocks.length}`);
  const missing = [];
  for (const block of blocks) {
    const code = (block.match(/^([A-Z_]+)"/) || [])[1] || '?';
    const name = (block.match(/"name":\s*"([^"]*)"/) || [])[1] || '';
    const telugu = (block.match(/"telugu":\s*"([^"]*)"/) || [])[1] || '';
    if (!TELUGU.test(telugu)) missing.push(`${code} (${name})`);
  }
  assert.deepEqual(missing, [], `packages with no Telugu name: ${missing.join(', ')}`);
});

test('the Telugu /vendors card title reads the package Telugu name', () => {
  const src = fs.readFileSync(PAGE, 'utf8');
  assert.match(
    src,
    /te\s*\?\s*\(?\s*p\.telugu/,
    'the card title must render p.telugu on the Telugu page, not p.name',
  );
  assert.doesNotMatch(
    src,
    /text-\[15px\]">\{te\s*\?\s*p\.name/,
    'the card title still renders p.name on the Telugu page',
  );
});
