/**
 * Regenerates src/lib/sitemap-dates.json.
 *
 * The sitemap used one hard-coded timestamp for every URL, so the dates could
 * not be read as freshness. A crawler compares lastModified against the copy it
 * already holds, so the date has to move when the page's own content moves, and
 * only then. Each route is dated from the last commit that changed the files
 * that render it, or its entry in the shared copy map.
 *
 * Dates come from git history, which the gate's depth-2 checkout does not have,
 * so the only place the dates themselves can be checked is a full clone. What
 * the gate CAN check is the other half: whether the files a date was computed
 * from have changed since. That is the `sources` map below, a fingerprint of the
 * exact files and copy block behind each route. It needs no history, so
 * scripts/sitemap-dates-fresh.test.mjs runs it in test:static and a copy edit
 * that was not followed by a regeneration fails in the pull request that made
 * it, instead of in a nightly nobody reads.
 *
 *   node scripts/sitemap-dates.mjs          # rewrite the JSON
 *   node scripts/sitemap-dates.mjs --check  # fail if the JSON is stale
 */
import { execFileSync } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const COPY_FILE = 'src/lib/metadata-i18n.ts';
const SEO_GROUP_FILES = ['src/lib/seo-pages.ts', 'src/app/(telugu)/castes/[slug]/page.tsx'];

const git = (...args) => execFileSync('git', ['-C', root, ...args], { encoding: 'utf8' });
const readText = (rel) => fs.readFileSync(path.join(root, rel), 'utf8');

/** Static routes declared in the sitemap table, in file order. */
function staticRoutes() {
  const source = readText('src/app/sitemap.ts');
  const routes = [...source.matchAll(/\{\s*path:\s*"([^"]+)"/g)].map((m) => m[1]);
  if (!routes.length) throw new Error('no static routes found in src/app/sitemap.ts');
  return routes;
}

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

/** Files that render a route: its own directory's components, or the root page. */
function routeFiles(route) {
  const base = route === '/' ? 'src/app/(telugu)' : `src/app/(telugu)${route}`;
  const dir = path.join(root, base);
  const files = [];
  if (!fs.existsSync(dir)) return files;
  for (const name of fs.readdirSync(dir)) {
    if (/\.(tsx|ts)$/.test(name)) files.push(path.join(base, name));
  }
  return files;
}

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
      const key = line.match(/^\s*"(\/[^"]*)":\s*\{/);
      if (key) { current = key[1]; continue; }
      if (/^[+-]\s*(te|en):\s*\{/.test(line) && current) {
        const seen = dates.get(current);
        if (!seen || date > seen) dates.set(current, date);
      }
    }
  }
  return dates;
}

/**
 * The exact text of each route's block in the shared copy map, keyed by route.
 * A fingerprint has to cover the same copy a date is derived from, and only that
 * route's copy: hashing the whole file would mark every route stale whenever any
 * one route's copy changed.
 */
function copyBlocks() {
  const text = readText(COPY_FILE);
  const blocks = new Map();
  const keys = [...text.matchAll(/^ {2}"(\/[^"]*)": \{$/gm)];
  for (let i = 0; i < keys.length; i += 1) {
    const start = keys[i].index;
    const end = i + 1 < keys.length ? keys[i + 1].index : text.length;
    blocks.set(keys[i][1], text.slice(start, end).trimEnd());
  }
  return blocks;
}

const digest = (parts) =>
  `sha256:${crypto.createHash('sha256').update(parts.join('\0')).digest('hex')}`;

/**
 * A fingerprint of everything a route's date is computed from: its own page
 * files and its own copy block. Same inputs as the date, so the gate check and
 * the generator cannot disagree about what "this route changed" means.
 */
export function routeFingerprints() {
  const blocks = copyBlocks();
  const routes = {};
  const missing = [];
  for (const route of staticRoutes()) {
    const parts = [];
    for (const file of routeFiles(route).sort()) {
      parts.push(`file:${file.replace(/\\/g, '/')}`, readText(file));
    }
    const block = blocks.get(route);
    if (block) parts.push(`copy:${route}`, block);
    if (!parts.length) { missing.push(route); continue; }
    routes[route] = digest(parts);
  }
  const groups = {};
  for (const [name, files] of Object.entries({ seo: SEO_GROUP_FILES })) {
    const parts = [];
    for (const file of files) {
      if (!fs.existsSync(path.join(root, file))) continue;
      parts.push(`file:${file}`, readText(file));
    }
    if (!parts.length) { missing.push(`group:${name}`); continue; }
    groups[name] = digest(parts);
  }
  return { routes, groups, missing };
}

function main() {
  const copies = copyDates();
  const dates = {};
  const missing = [];
  for (const route of staticRoutes()) {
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
    seo: isoDay([lastTouched(SEO_GROUP_FILES)].filter(Boolean).sort().pop()),
  };

  const fingerprints = routeFingerprints();
  if (fingerprints.missing.length) {
    throw new Error(`no source files or copy for: ${fingerprints.missing.join(', ')}`);
  }

  const payload = {
    $comment: 'Generated by scripts/sitemap-dates.mjs from git history. Run it after changing page copy; do not hand-edit.',
    generatedAt: new Date().toISOString(),
    head: git('rev-parse', '--short', 'HEAD').trim(),
    dates,
    groups,
    sources: fingerprints.routes,
    groupSources: fingerprints.groups,
  };
  const target = path.join(root, 'src/lib/sitemap-dates.json');
  const next = JSON.stringify(payload, null, 2) + '\n';
  if (process.argv.includes('--check')) {
    const current = fs.existsSync(target) ? fs.readFileSync(target, 'utf8') : '';
    const strip = (s) => { const o = JSON.parse(s || '{"dates":{}}'); delete o.generatedAt; delete o.head; return JSON.stringify(o); };
    if (strip(current) !== strip(next)) {
      console.error('src/lib/sitemap-dates.json is stale. Run: node scripts/sitemap-dates.mjs');
      process.exit(1);
    }
    console.log('sitemap dates are current');
  } else {
    fs.writeFileSync(target, next);
    console.log(`wrote ${Object.keys(dates).length} route dates`);
  }
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main();
}
