import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { spawnSync } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { reachByModule, routeFileSets } from './sitemap-route-files.mjs';

const read = (p) => fs.readFileSync(new URL('../src/' + p, import.meta.url), 'utf8');
const sitemap = read('app/sitemap.ts');
const generated = JSON.parse(read('lib/sitemap-dates.json'));

/** Static route paths declared in the sitemap table. */
const declared = [...sitemap.matchAll(/\{\s*path:\s*"([^"]+)"/g)].map((m) => m[1]);

test('every sitemap route carries its own generated revision date', () => {
  assert.ok(declared.length >= 25, `expected the full route table, saw ${declared.length}`);
  const missing = declared.filter((p) => !generated.dates[p]);
  assert.deepEqual(missing, [], 'routes with no generated date: ' + missing.join(', '));
  const orphaned = Object.keys(generated.dates).filter((p) => !declared.includes(p));
  assert.deepEqual(orphaned, [], 'stale dates for routes no longer in the table: ' + orphaned.join(', '));
  for (const [route, date] of Object.entries(generated.dates)) {
    assert.match(date, /^\d{4}-\d{2}-\d{2}$/, `${route} has a malformed date: ${date}`);
  }
});

test('the dates are per route, not one shared constant', () => {
  const values = new Set(Object.values(generated.dates));
  assert.ok(values.size > 1, 'every route carries the same date again, which is the defect this replaces');
  assert.ok(!values.has('2026-11-13'), 'the old hard-coded timestamp is back');
  assert.match(generated.$comment, /scripts\/sitemap-dates\.mjs/, 'the file must say how it is generated');
});

test('the sitemap reads the generated dates instead of a literal', () => {
  assert.match(sitemap, /from "@\/lib\/sitemap-dates\.json"/);
  assert.doesNotMatch(sitemap, /new Date\("2026-11-13/);
  assert.doesNotMatch(sitemap, /lastModified:\s*now\b/);
});

test('public pages that are not dashboards are listed', () => {
  for (const path of ['/events', '/status']) {
    assert.ok(declared.includes(path), `${path} is public and indexable, so the sitemap must list it`);
  }
});

test('noindex routes stay out of the sitemap', () => {
  // These three answer `noindex, nofollow`; a sitemap entry for them would be
  // submitted and then rejected. They become sitemap material only if and when
  // their robots policy changes.
  for (const path of ['/contact/resolve', '/vendors/campaign', '/vendors/kit']) {
    assert.ok(!declared.includes(path), `${path} is noindex and must not be submitted`);
  }
});

/**
 * The dates file is a build artefact.
 *
 * It used to be committed and the gate compared its bytes against what git history
 * says - a comparison that can never settle, because a squash merge rewrites the
 * commit dates the comparison is built on. On 2027-01-02 that reddened main's own
 * gate on 21dc924f after a clean branch, and no re-run could clear it.
 *
 * These assertions keep the class closed rather than the file regenerated: the file
 * must not be tracked, something must generate it before each consumer, and the gate
 * must generate rather than compare.
 */
test('the dates file is generated, never committed', () => {
  const tracked = spawnSync('git', ['-C', new URL('..', import.meta.url).pathname, 'ls-files', '--error-unmatch', 'src/lib/sitemap-dates.json'], { encoding: 'utf8' });
  assert.notEqual(
    tracked.status,
    0,
    'src/lib/sitemap-dates.json is committed again. The dates come from git history, so a committed copy goes stale on the first squash merge that touches a page and reddens main for a reason nobody can fix on the branch.',
  );

  const pkg = JSON.parse(fs.readFileSync(new URL('../package.json', import.meta.url), 'utf8'));
  for (const script of ['prebuild', 'pretest:static', 'predev']) {
    assert.match(
      pkg.scripts[script] || '',
      /sitemap-dates\.mjs/,
      `${script} must generate the dates file: a consumer that runs without it reads a file that is not in the tree`,
    );
  }

  const workflow = fs.readFileSync(new URL('../../.github/workflows/ci.yml', import.meta.url), 'utf8');
  assert.match(workflow, /Sitemap dates are generated for every route/, 'the gate step must say it generates the file');
  assert.match(workflow, /node scripts\/sitemap-dates\.mjs --check/, 'the gate must still run the generator');
});

test('the generator refuses a history it cannot read, and keeps the file where it cannot run', () => {
  const script = fs.readFileSync(new URL('./sitemap-dates.mjs', import.meta.url), 'utf8');
  // A shallow clone dates every route from the tip, which is the defect this file
  // exists to remove, so it must refuse rather than invent. The gate's own step
  // unshallows first; test:static runs after it for exactly this reason.
  assert.match(script, /is-shallow-repository/, 'the generator must check whether the clone is shallow');
  assert.match(script, /shallow clone: the route dates need full history/, 'a shallow clone must be refused, not guessed at');
  // A container build has no git and no .git: there the file is generated before the
  // build and copied in, so the generator keeps it instead of failing a build that
  // cannot answer.
  assert.match(script, /keeping the route dates generated before the build/, 'a build context with no git must keep the generated file');
});

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const sets = routeFileSets(root, declared);
const reachedBy = reachByModule(root, declared);

test('a route is dated from the component that renders its body', () => {
  // The defect this fixes: both page.tsx files last changed 2026-11-24 while the
  // components they render changed in December, so the sitemap claimed the pages
  // had not moved since November.
  assert.ok(sets.get('/lagna-patrika').includes('src/components/LagnaPatrikaStudio.tsx'),
    '/lagna-patrika renders LagnaPatrikaStudio.tsx, so that file dates it');
  assert.ok(sets.get('/pelli-choopulu').includes('src/components/PelliChoopuluGuide.tsx'),
    '/pelli-choopulu renders PelliChoopuluGuide.tsx, so that file dates it');
  assert.notEqual(generated.dates['/lagna-patrika'], '2026-11-24', 'the November date is back');
  assert.notEqual(generated.dates['/pelli-choopulu'], '2026-11-24', 'the November date is back');
});

test('a module more than one route reaches is shared, and dates none of them', () => {
  // The guard against the defect returning the other way: if the walk ever counts
  // a shared module as one page's content, a footer or shell change redates pages
  // whose own copy did not move, and a permanently-moving lastmod is ignored.
  const shared = [...reachedBy].filter(([, routes]) => routes.size > 1).map(([file]) => file);
  assert.ok(shared.length >= 50, `expected a large shared surface, saw ${shared.length}`);
  for (const [route, files] of sets) {
    for (const file of files) {
      assert.equal(reachedBy.get(file).size, 1, `${route} is dated from ${file}, which ${reachedBy.get(file).size} routes reach`);
    }
  }
  for (const chrome of ['src/components/SiteFooter.tsx', 'src/components/SupportBot.tsx', 'src/lib/metadata-i18n.ts']) {
    assert.ok(reachedBy.has(chrome), `${chrome} is not in the graph at all`);
    assert.ok(reachedBy.get(chrome).size > 1, `${chrome} must be reached by many routes`);
    for (const [route, files] of sets) assert.ok(!files.includes(chrome), `${route} is dated from chrome ${chrome}`);
  }
});

test('every route keeps its own files in its dated set', () => {
  // A route whose dated set has lost its own page.tsx is the defect returning.
  for (const route of declared) {
    const own = route === '/' ? 'src/app/(telugu)/page.tsx' : `src/app/(telugu)${route}/page.tsx`;
    assert.ok(sets.get(route).includes(own), `${route} does not date from ${own}`);
  }
});
