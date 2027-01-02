/**
 * Regenerates src/lib/sitemap-dates.json.
 *
 * The sitemap used one hard-coded timestamp for every URL, so the dates could
 * not be read as freshness. A crawler compares lastModified against the copy it
 * already holds, so the date has to move when the page's own content moves, and
 * only then. Each route is dated from the last commit that changed the files
 * that render it, or its entry in the shared copy map.
 *
 *   node scripts/sitemap-dates.mjs          # rewrite the JSON
 *   node scripts/sitemap-dates.mjs --check  # generate, then fail if a route is left undated
 *
 * The JSON is a BUILD ARTEFACT and is not committed: it is generated before the
 * build, before test:static and before dev, and `--check` validates the generator
 * rather than comparing against a committed copy. See the note above the write.
 */
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { routeFileSets } from './sitemap-route-files.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const git = (...args) => execFileSync('git', ['-C', root, ...args], { encoding: 'utf8' });

// WHERE THIS CAN AND CANNOT RUN.
//
// The dates come from git history, so a shallow clone cannot answer: every path
// looks last-changed at the tip and every route gets the same date. The gate's own
// step unshallows first; this refuses rather than inventing dates, because one
// shared date is the defect this file exists to remove.
//
// A container build has no git at all and no .git in the context. There the file is
// generated before the build and copied in, so this keeps what is already there
// instead of failing a build that cannot answer.
const targetFile = path.join(root, 'src/lib/sitemap-dates.json');

// --if-present: the file is generated once, in a job that has the history, and the
// build that follows keeps it. Without this the build would regenerate in every job,
// and every job would then need full history for a file it does not own.
if (process.argv.includes('--if-present') && fs.existsSync(targetFile)) {
  console.log('route dates already generated; keeping them');
  process.exit(0);
}
function gitAnswers() {
  try {
    execFileSync('git', ['-C', root, 'rev-parse', '--git-dir'], { stdio: 'ignore' });
    return true;
  } catch {
    return false;
  }
}
if (!gitAnswers()) {
  if (fs.existsSync(targetFile)) {
    console.log('no git in this build context; keeping the route dates generated before the build');
    process.exit(0);
  }
  console.error('no git in this build context and no src/lib/sitemap-dates.json: the route dates cannot be generated here');
  process.exit(1);
}
if (execFileSync('git', ['-C', root, 'rev-parse', '--is-shallow-repository'], { encoding: 'utf8' }).trim() === 'true') {
  console.error('shallow clone: the route dates need full history. Run git fetch --unshallow first (the gate does this in its own step).');
  process.exit(1);
}
const sitemapSource = fs.readFileSync(path.join(root, 'src/app/sitemap.ts'), 'utf8');
const COPY_FILE = 'src/lib/metadata-i18n.ts';

/** Static routes declared in the sitemap table, in file order. */
const routes = [...sitemapSource.matchAll(/\{\s*path:\s*"([^"]+)"/g)].map((m) => m[1]);
if (!routes.length) throw new Error('no static routes found in src/app/sitemap.ts');

const isoDay = (value) => value.slice(0, 10);

/** Latest commit date for a set of paths, or null when git knows none of them. */
function lastTouched(paths) {
  let latest = null;
  for (const p of paths) {
    try {
      const out = git('log', '-1', '--format=%cI', '--', p).trim();
      if (out && (!latest || out > latest)) latest = out;
    } catch { /* path never committed */ }
  }
  return latest;
}

/**
 * Files that render a route: its own directory plus the modules only that route
 * reaches, so a body rendered from a component elsewhere is dated from it. The
 * walk stops at a module more than one route reaches, because that is chrome or
 * another page's content; scripts/sitemap-route-files.mjs draws the line from the
 * graph and says why.
 */
const fileSets = routeFileSets(root, routes);
const routeFiles = (route) => fileSets.get(route) || [];

/**
 * Route keys touched by each commit to the shared copy map. A changed te:/en:
 * line belongs to the nearest route key above it inside the same hunk, which is
 * how the file is laid out.
 */
function copyDates() {
  const dates = new Map();
  const log = git('log', '--format=%x00%cI', '-p', '--', COPY_FILE);
  for (const chunk of log.split('\0').slice(1)) {
    const [dateLine, ...rest] = chunk.split('\n');
    const date = dateLine.trim();
    if (!/^\d{4}-\d{2}-\d{2}T/.test(date)) continue;
    let current = null;
    for (const line of rest) {
      // A route entry this commit adds or removes carries the diff prefix, so the
      // key line is matched with it allowed. Without that, a newly added block's
      // te:/en: lines were credited to whichever route key appeared above it in the
      // same hunk: the /account-closed and /support/new copy added on 27 Dec dated
      // "/" to 2026-12-27, a day the homepage itself did not change.
      const key = line.match(/^[+-]?\s*"(\/[^"]*)":\s*\{/);
      if (key) { current = key[1]; continue; }
      if (/^[+-]\s*(te|en):\s*\{/.test(line) && current) {
        const seen = dates.get(current);
        if (!seen || date > seen) dates.set(current, date);
      }
    }
  }
  return dates;
}

const copies = copyDates();
const dates = {};
const missing = [];
for (const route of routes) {
  const fromFiles = lastTouched(routeFiles(route));
  const fromCopy = copies.get(route) || null;
  const latest = [fromFiles, fromCopy].filter(Boolean).sort().pop() || null;
  if (!latest) { missing.push(route); continue; }
  dates[route] = isoDay(latest);
}
if (missing.length) throw new Error(`no source date for: ${missing.join(', ')}`);

const groups = {
  // Programmatic community pages are generated from one data module; they share
  // that module's revision date rather than inventing one per slug.
  seo: isoDay([lastTouched(['src/lib/seo-pages.ts', 'src/app/(telugu)/castes/[slug]/page.tsx'])].filter(Boolean).sort().pop()),
};

const payload = {
  $comment: 'Generated by scripts/sitemap-dates.mjs from git history. Run it after changing page copy; do not hand-edit.',
  generatedAt: new Date().toISOString(),
  head: git('rev-parse', '--short', 'HEAD').trim(),
  dates,
  groups,
};
const target = path.join(root, 'src/lib/sitemap-dates.json');
const next = JSON.stringify(payload, null, 2) + '\n';
// THE FILE IS A BUILD ARTEFACT, NOT A SOURCE OF TRUTH.
//
// It used to be committed, and `--check` compared the committed bytes against what
// git history says. That comparison could never settle: the dates come from
// `git log -1 -- <path>`, and a squash merge rewrites those commit dates, so every
// page-touching merge made main's own copy stale by construction. Regenerating on
// the branch only moved the staleness one commit later - it reddened main's gate on
// 2027-01-02 on commit 21dc924f after a clean branch, and no re-run could clear it.
//
// So the file is generated, never compared. `--check` now means "the generator runs
// and every route gets a date", which is the property that actually matters, and the
// staleness question is gone because there is no committed copy to go stale.
fs.mkdirSync(path.dirname(target), { recursive: true });
fs.writeFileSync(target, next);

if (process.argv.includes('--check')) {
  const written = JSON.parse(fs.readFileSync(target, 'utf8'));
  const covered = Object.keys(written.dates || {});
  const absent = routes.filter((route) => !covered.includes(route));
  if (absent.length) {
    console.error(`the generator left ${absent.length} route(s) undated: ${absent.join(', ')}`);
    process.exit(1);
  }
  console.log(`sitemap dates generated: ${covered.length} route dates covering all ${routes.length} routes`);
} else {
  console.log(`wrote ${Object.keys(dates).length} route dates`);
}
