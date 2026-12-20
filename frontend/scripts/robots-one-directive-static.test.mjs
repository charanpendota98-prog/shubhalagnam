import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const SRC = new URL('../src/', import.meta.url);
const APP = new URL('../src/app/', import.meta.url);

function walk(dir) {
  const out = [];
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = new URL(e.name + (e.isDirectory() ? '/' : ''), dir);
    if (e.isDirectory()) out.push(...walk(full));
    else if (/\.(tsx|ts)$/.test(e.name)) out.push(full);
  }
  return out;
}

const files = walk(SRC);
const rel = (u) => u.pathname.split('/src/')[1];

// The served-bytes half of this lives in tests/robots-single-directive.spec.ts, which
// needs a running server. This half needs none, so it can run in test:static and catch
// the mistake at the moment it is typed: a layout that declares index/follow stamps it
// onto 404 responses, where Next adds its own "noindex" - two directives, one of them a
// lie. That is how /org, /castes and /p shipped on 20 Dec 2026.
test('no route declares index: true - it is the default and it overrides a 404 noindex', () => {
  const offenders = [];
  for (const f of files) {
    if (/robots\s*:\s*\{[^}]*index\s*:\s*true/.test(fs.readFileSync(f, 'utf8'))) offenders.push(rel(f));
  }
  assert.deepEqual(offenders, [], 'these declare robots index:true: ' + offenders.join(', '));
});

test('no 404-capable segment declares its own robots directive', () => {
  const offenders = [];
  for (const f of files) {
    const name = rel(f) || '';
    const notFoundFamily = /app\/.*(not-found\.tsx$|\[\.\.\.missing\]\/(page|layout)\.tsx$)/.test(name);
    const dynamicSegment = /app\/.*\/(org|p|castes)\/\[slug\]\/(page|layout)\.tsx$/.test(name);
    if (!notFoundFamily && !dynamicSegment) continue;
    if (/robots\s*:/.test(fs.readFileSync(f, 'utf8'))) offenders.push(name);
  }
  assert.deepEqual(offenders, [], 'these 404-capable segments declare robots: ' + offenders.join(', '));
});

test('the shared locale shell declares no robots at all', () => {
  // The defect was not a page declaring the wrong thing - it was the shell both locale
  // groups export their metadata from declaring index:true, which stamped "index,
  // follow" onto every 404 under both groups. A guard that only read page.tsx files
  // would have passed on every page while the shell poisoned all of them.
  const shell = files.find((u) => /components\/StaticLocaleShell\.tsx$/.test(u.pathname));
  assert.ok(shell, 'StaticLocaleShell.tsx is missing - the locale layouts export their metadata from it');
  const body = fs.readFileSync(shell, 'utf8');
  assert.doesNotMatch(body, /robots\s*:/, 'the shared shell declares a robots directive again; a 404 under it will contradict it');
});

test('no single file declares robots twice', () => {
  const offenders = [];
  for (const f of files) {
    const hits = (fs.readFileSync(f, 'utf8').match(/robots\s*:/g) || []).length;
    if (hits > 1) offenders.push(`${rel(f)} (${hits})`);
  }
  assert.deepEqual(offenders, [], 'more than one robots declaration: ' + offenders.join(', '));
});

test('the noindex that keeps private pages out is still declared', () => {
  for (const mustKeep of ['app/(telugu)/matches/page.tsx', 'app/(telugu)/requests/page.tsx', 'app/(telugu)/admin/page.tsx', 'app/(telugu)/login/page.tsx']) {
    const f = files.find((u) => rel(u) === mustKeep);
    assert.ok(f, `${mustKeep} is missing`);
    assert.match(fs.readFileSync(f, 'utf8'), /robots\s*:\s*\{[^}]*index\s*:\s*false/,
      `${mustKeep} lost its noindex - private pages must stay out of search`);
  }
});
