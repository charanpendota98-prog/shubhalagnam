// The guard's own tests, in both directions. A diff gate that has only ever been seen green is
// the failure this file exists to prevent, so every case here asserts a FAILURE as well as a pass:
// an added caller, a removed caller, a changed unnamed count, and no build at all.
//
// Run: node --test scripts/ssr-search-callers.test.mjs

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, mkdirSync, writeFileSync, rmSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { tmpdir } from 'node:os';
import { fileURLToPath } from 'node:url';

const SCRIPT = join(dirname(fileURLToPath(import.meta.url)), 'ssr-search-callers.mjs');
const NEEDLE = 'fetch("/api/search")';

function fixture(chunks) {
  const root = mkdtempSync(join(tmpdir(), 'ssr-callers-'));
  const next = join(root, '.next');
  for (const rel of chunks) {
    const p = join(next, rel);
    mkdirSync(dirname(p), { recursive: true });
    writeFileSync(p, `${NEEDLE}\n`);
  }
  return { root, next, committed: join(root, 'committed.json') };
}

function run(args) {
  return spawnSync(process.execPath, [SCRIPT, ...args], { encoding: 'utf8' });
}

const CHUNK_A = 'server/chunks/ssr/src_app_(telugu)_search_[id]_0fcpd5x_7b879._.js';
const CHUNK_B = 'server/chunks/ssr/src_components_control_Dashboard_tsx_0tjzbi03astig._.js';
const CHUNK_NEW = 'server/chunks/ssr/src_app_(telugu)_matches_page-client_tsx_07bcb-na902hr._.js';

test('a build that matches the committed list passes', () => {
  const f = fixture([CHUNK_A, CHUNK_B]);
  const w = run(['--write', '--next', f.next, '--committed', f.committed]);
  assert.equal(w.status, 0, w.stderr);
  const c = run(['--check', '--next', f.next, '--committed', f.committed]);
  assert.equal(c.status, 0, c.stderr);
  assert.match(c.stdout, /PASS - 2 named caller\(s\)/);
  rmSync(f.root, { recursive: true, force: true });
});

test('RED: a new server-side caller that the committed list does not name fails, and is named', () => {
  const f = fixture([CHUNK_A, CHUNK_B]);
  assert.equal(run(['--write', '--next', f.next, '--committed', f.committed]).status, 0);
  // the same build plus one more caller, as an edit moving a browser fetch onto the server would
  const p = join(f.next, CHUNK_NEW);
  mkdirSync(dirname(p), { recursive: true });
  writeFileSync(p, `${NEEDLE}\n`);
  const c = run(['--check', '--next', f.next, '--committed', f.committed]);
  assert.equal(c.status, 1, 'an added caller must fail the gate');
  assert.match(c.stderr, /ADDED: src\/app\/\(telugu\)\/matches\/page-client\.tsx/);
  rmSync(f.root, { recursive: true, force: true });
});

test('RED: a caller that the committed list names but the build no longer carries fails, and is named', () => {
  const f = fixture([CHUNK_A, CHUNK_B]);
  assert.equal(run(['--write', '--next', f.next, '--committed', f.committed]).status, 0);
  rmSync(join(f.next, CHUNK_B));
  const c = run(['--check', '--next', f.next, '--committed', f.committed]);
  assert.equal(c.status, 1, 'a removed caller must fail the gate');
  assert.match(c.stderr, /REMOVED: src\/components\/control\/Dashboard\.tsx/);
  rmSync(f.root, { recursive: true, force: true });
});

test('RED: a chunk with no module path is counted, and a change in that count fails', () => {
  const ROLE = 'server/chunks/[root-of-the-server]__14dbrxg7wl1-4._.js';
  const f = fixture([CHUNK_A, ROLE]);
  assert.equal(run(['--write', '--next', f.next, '--committed', f.committed]).status, 0);
  // a second unnamed chunk appears; it has no module path to name, so only the count can catch it
  const p = join(f.next, 'server/chunks/_1ujnotsmw72sn._.js');
  mkdirSync(dirname(p), { recursive: true });
  writeFileSync(p, `${NEEDLE}\n`);
  const c = run(['--check', '--next', f.next, '--committed', f.committed]);
  assert.equal(c.status, 1, 'a new unnamed caller must fail the gate');
  assert.match(c.stderr, /COUNT: 1 chunk\(s\) with no module path/);
  rmSync(f.root, { recursive: true, force: true });
});

test('RED: no build at all is a failure, not an empty list', () => {
  const root = mkdtempSync(join(tmpdir(), 'ssr-callers-'));
  const c = run(['--check', '--next', join(root, 'no-build-here'), '--committed', join(root, 'c.json')]);
  assert.equal(c.status, 2, 'a gate that cannot see its subject must not pass');
  assert.match(c.stderr, /no build at/);
  rmSync(root, { recursive: true, force: true });
});

test('the key is the module path, so a content hash moving does not fail the gate', () => {
  const f = fixture([CHUNK_A]);
  assert.equal(run(['--write', '--next', f.next, '--committed', f.committed]).status, 0);
  // the same module rebuilt: same module path, different content hash
  rmSync(join(f.next, CHUNK_A));
  const rebuilt = 'server/chunks/ssr/src_app_(telugu)_search_[id]_zz9q1w2_e3r4t._.js';
  const p = join(f.next, rebuilt);
  mkdirSync(dirname(p), { recursive: true });
  writeFileSync(p, `${NEEDLE}\n`);
  const c = run(['--check', '--next', f.next, '--committed', f.committed]);
  assert.equal(c.status, 0, `a rebuild must not fail the gate: ${c.stderr}`);
  rmSync(f.root, { recursive: true, force: true });
});
