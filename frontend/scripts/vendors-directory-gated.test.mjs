/**
 * The directory is not offered to members until it has one real listing.
 *
 * /vendors is a vendor-acquisition page with a directory's furniture bolted on. With zero
 * listings, a couple who followed the nav or footer link found eighteen category names and
 * "0 vendors". So the nav and footer entries are gated on the API's own answer, the
 * eighteen-category roll-call and the filter rail of zeros come off the empty page, and the
 * vendor offer and its disclaimer stay word for word.
 *
 * Both directions are asserted, because a conditional that has never been seen to switch on
 * is the same defect as a guard that never ran: zero listings must remove the entry, and one
 * listing must bring it back.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { vendorsDirectoryLinkable, vendorNavItems } from '../src/lib/vendors-empty.mjs';

const ROOT = path.resolve(import.meta.dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

test('zero listings: the nav and footer do not offer the directory', () => {
  assert.equal(vendorsDirectoryLinkable(true), false);
});

test('one listing: the entry comes back by itself', () => {
  assert.equal(vendorsDirectoryLinkable(false), true);
});

test('an unreadable directory is not evidence of a listing', () => {
  assert.equal(vendorsDirectoryLinkable(null), false);
  assert.equal(vendorsDirectoryLinkable(undefined), false);
});

test('both layouts resolve the answer on the server and pass it into the shell', () => {
  for (const rel of ['src/app/(telugu)/layout.tsx', 'src/app/(english)/layout.tsx']) {
    const layout = read(rel);
    assert.match(layout, /vendorsDirectoryLinkable\(await loadVendorsEmpty\(\)\)/, `${rel} must resolve it on the server`);
    assert.match(layout, /vendorsListed=\{vendorsListed\}/, `${rel} must pass it to the shell`);
  }
  const shell = read('src/components/StaticLocaleShell.tsx');
  assert.match(shell, /vendorsListed=\{vendorsListed\}/, 'the header must receive it');
  assert.match(shell, /<SiteFooter shareKitPrice=\{shareKitPrice\} vendorsListed=\{vendorsListed\} \/>/, 'the footer must receive it');
});

const MENU = [{ href: "/about" }, { href: "/vendors" }, { href: "/vendors/register" }];

test('the menu keeps the directory entry when a listing is live', () => {
  const kept = vendorNavItems(MENU, true);
  assert.deepEqual(kept.map((i) => i.href), ["/about", "/vendors", "/vendors/register"]);
});

test('the menu drops only the directory entry when nothing is listed', () => {
  const kept = vendorNavItems(MENU, false);
  assert.deepEqual(kept.map((i) => i.href), ["/about", "/vendors/register"],
    'the registration funnel must survive; only the directory link goes');
});

test('the header drops the entry when nothing is listed', () => {
  const header = read('src/components/SiteHeader.tsx');
  assert.match(header, /vendorsListed = false/, 'the header takes the answer as a prop');
  assert.match(header, /vendorNavItems\(NAV_DESKTOP_MORE, vendorsListed\)/, 'the desktop menu is filtered by the tested helper');
  assert.match(header, /vendorNavItems\(NAV_MOBILE_MORE, vendorsListed\)/, 'the mobile menu is filtered by the tested helper');
  assert.match(header, /desktopMoreItems\.map/, 'the desktop menu renders the filtered list');
  assert.match(header, /mobileMoreItems\.map/, 'the mobile menu renders the filtered list');
});

test('the footer drops the link and its (18 categories) label when nothing is listed', () => {
  const footer = read('src/components/SiteFooter.tsx');
  assert.match(footer, /vendorsListed = false/, 'the footer takes the answer as a prop');
  assert.match(footer, /vendorNavItems\(col\.links, vendorsListed\)/, 'the footer is filtered by the tested helper');
  assert.doesNotMatch(footer, /Wedding Vendors \(18 categories\)/, 'the (18 categories) label is gone');
});

test('the empty page shows one sentence, not a roll-call of eighteen categories', () => {
  const page = read('src/app/(telugu)/vendors/page-client.tsx');
  assert.match(page, /const directoryEmpty = !loading && !listError && !cat && !district && !q\.trim\(\)/, 'only an unfiltered, confirmed zero counts');
  assert.match(page, /\{directoryEmpty\s*\n\s*\? \(te \? NO_LISTINGS_LEAD_TE : NO_LISTINGS_LEAD_EN\)/, 'the lead sentence replaces the category list');
  assert.match(page, /\{!directoryEmpty && <section[^>]*>/, 'the filter rail is not rendered when empty');
  assert.match(page, /\{!directoryEmpty && <>\<span className="mv-stage__chip">/, 'the category and vendor count chips are not rendered when empty');
});

test('the vendor offer and its disclaimer survive word for word', () => {
  const page = read('src/app/(telugu)/vendors/page-client.tsx');
  assert.match(page, /మీ వ్యాపారాన్ని ఈ జాబితాలో చేర్చుకోండి\. డబ్బు చెల్లిస్తే మీ వ్యాపారం ఈ జాబితాలో కనిపిస్తుంది, అంతే\. చెల్లించినా మేము మీ వ్యాపారాన్ని వెరిఫై చేయము, మీ గుర్తింపును కూడా వెరిఫై చేయము\./);
  assert.match(page, /Paying places your business in this list\. It does not verify your business or your identity\./);
  assert.match(page, /Register from ₹/, 'the price-bearing CTA is intact');
});

test('the home section keeps its sentence but loses the rail and both links when empty', () => {
  const showcase = read('src/components/HomeVendorsShowcase.tsx');
  assert.match(showcase, /const directoryEmpty = !loading && vendors\.length === 0/);
  assert.match(showcase, /\{!directoryEmpty && <PillScroller/, 'the category rail is gated');
  assert.match(showcase, /\{!directoryEmpty && <Link\s*\n\s*href="\/vendors"/, 'the View All link is gated');
  assert.match(showcase, /\{!directoryEmpty && <Button href="\/vendors"/, 'the empty-state directory button is gated');
  assert.match(showcase, /Only vendor-submitted listings appear here\. Until the first one arrives, this section stays empty\./);
  assert.match(showcase, /\{!directoryEmpty && <div className="inline-flex[^"]*">\s*\n\s*<Store/, 'the WEDDING SERVICES DIRECTORY badge is gated too');
  assert.doesNotMatch(showcase, /^\s*<div className="inline-flex items-center gap-1\.5 px-3 py-0\.5[\s\S]{0,200}WEDDING SERVICES DIRECTORY/m, 'the badge is not left ungated');
});
