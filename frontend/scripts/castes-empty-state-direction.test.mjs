/**
 * The /castes empty state has to know which view it is standing in.
 *
 * The page has two views. The hub list is the communities that have a channel; the
 * registration list covers Hindu, Muslim and Christian communities. A visitor who
 * searches "Dudekula" in the hub view used to be told "no communities match these
 * filters - choose Other / self-described when you register", while the same page's
 * other view had Dudekula with four sub-communities one click away. That is a page
 * telling a member their community does not exist.
 *
 * So the empty state must: say what THIS view holds, say what the registration list
 * covers with counts taken from the collection (never typed), and offer the switch
 * without losing the query the visitor already typed.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { REGISTRATION_COMMUNITIES, COMMUNITIES_BY_RELIGION } from '../src/lib/telugu-data.ts';

const source = fs.readFileSync('src/app/(telugu)/castes/castes-client.tsx', 'utf8');
const start = source.indexOf('{/* Empty state.');
const end = source.indexOf('{/* Bottom Navigation CTA Bar */}', start);
const block = start >= 0 && end > start ? source.slice(start, end) : '';

test('the empty state exists and branches on the view it is in', () => {
  assert.ok(block, 'the empty-state block was not found; the anchors in this test are stale');
  assert.match(block, /directoryMode === "HUBS"/,
    'the empty state must say different things in the hub view and the registration view');
});

test('the counts in the copy come from the collection, not from the copy', () => {
  for (const religion of ['Hindu', 'Muslim', 'Christian']) {
    assert.match(block, new RegExp(`registrationCounts\\.${religion}`),
      `the empty state must show the ${religion} count from REGISTRATION_COMMUNITIES`);
  }
  const typed = block.match(/హిందూ \d|ముస్లిం \d|క్రైస్తవ \d|Hindu \d|Muslim \d|Christian \d/g) || [];
  assert.deepEqual(typed, [],
    'a count typed into the copy drifts the moment a community is added; this page has already drifted once');
});

test('the collection those counts come from covers all three traditions', () => {
  const counted = {};
  for (const community of REGISTRATION_COMMUNITIES) {
    counted[community.religion] = (counted[community.religion] || 0) + 1;
  }
  const total = Object.values(counted).reduce((a, b) => a + b, 0);
  assert.equal(total, REGISTRATION_COMMUNITIES.length, 'every registration option belongs to a religion');
  for (const religion of ['Hindu', 'Muslim', 'Christian']) {
    assert.equal(counted[religion], COMMUNITIES_BY_RELIGION[religion].length,
      `the ${religion} count the copy prints must be that religion's list length`);
    assert.ok(counted[religion] > 0, `the ${religion} list must not be empty`);
  }
});

test('the hub view offers the switch, and the switch keeps the query', () => {
  assert.match(block, /changeDirectoryMode\("REGISTRATION"\)/,
    'a visitor whose community is in the other view must be able to get there from the empty state');
  assert.match(block, /search\.trim\(\)/,
    'the switch must carry the name the visitor already typed instead of making them retype it');
  assert.ok(!/setSearch\(/.test(block), 'the empty state must not clear the search');
  const switcher = source.slice(source.indexOf('const changeDirectoryMode'), source.indexOf('const clearDirectoryFilters'));
  assert.ok(!/setSearch\(/.test(switcher), 'switching views must not clear the query');
});

test('the registration advice belongs to the registration view only', () => {
  const advice = block.match(/Other \/ self-described/g) || [];
  assert.equal(advice.length, 2,
    'the "choose Other / self-described" advice belongs to the registration branch, in both languages; '
    + 'in the hub view it is wrong, because the community may be in the other list');
});
