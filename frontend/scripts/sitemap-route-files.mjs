/**
 * Which files render each sitemap route.
 *
 * A route's own directory is not enough. Two routes render their body from a
 * component elsewhere: /lagna-patrika from components/LagnaPatrikaStudio.tsx and
 * /pelli-choopulu from components/PelliChoopuluGuide.tsx. Their page.tsx files
 * last changed in November, so the sitemap told a crawler those pages had not
 * changed since November while their content changed in December.
 *
 * Following the imports fixes that only if the walk stops before the shell.
 * Every route imports the layout, the locale helpers and the copy map, so a walk
 * that counted everything would move every route's date the day any shared file
 * was touched - the same untruth pointing the other way, and a permanently
 * moving lastmod is what a crawler learns to ignore.
 *
 * The stop is drawn from the graph, not from a list of names: a module reached
 * by more than one route is shared, so it is chrome or another page's content,
 * and it is not this route's own content. The graph justifies the line: of 211
 * modules reachable from the 33 routes, 157 are reached by exactly one route and
 * the rest trail off through 2, 3, 4 ... 33. Nothing here has to be maintained,
 * and nothing goes stale when a component is added, renamed or shared.
 *
 * src/lib/metadata-i18n.ts is shared by all 33 routes and so is excluded, which
 * is right: it is the copy map, and copyDates() already dates a route from that
 * route's own entries in it.
 */
import fs from 'node:fs';
import path from 'node:path';

const APP_DIR = 'src/app/(telugu)';
const SOURCE_EXTS = ['.tsx', '.ts', '.jsx', '.js', '.mjs', '.json'];
const IMPORT_RE = /(?:import|export)[\s\S]*?from\s*["']([^"']+)["']|import\(\s*["']([^"']+)["']\s*\)/g;

/** Framework files that wrap every route in their directory, not one page's content. */
const CONVENTION = /^(layout|template|error|global-error|not-found|loading)\.(tsx|ts)$/;

/** Files that sit directly in a route's own directory, or the root page's. */
export function ownFiles(root, route) {
  const base = route === '/' ? APP_DIR : `${APP_DIR}${route}`;
  const dir = path.join(root, base);
  const files = [];
  if (!fs.existsSync(dir)) return files;
  for (const name of fs.readdirSync(dir)) {
    if (/\.(tsx|ts)$/.test(name) && !CONVENTION.test(name)) files.push(`${base}/${name}`);
  }
  return files;
}

/** Resolve an import specifier to a repo-relative source file; null for a package. */
export function resolveImport(root, fromFile, spec) {
  let target;
  if (spec.startsWith('@/')) target = `src/${spec.slice(2)}`;
  else if (spec.startsWith('.')) target = path.posix.normalize(path.posix.join(path.posix.dirname(fromFile), spec));
  else return null;
  const candidates = [target, ...SOURCE_EXTS.map((e) => target + e), ...SOURCE_EXTS.map((e) => `${target}/index${e}`)];
  for (const candidate of candidates) {
    try { if (fs.statSync(path.join(root, candidate)).isFile()) return candidate; } catch { /* not this one */ }
  }
  return null;
}

/** Source files a file imports, resolved to repo-relative paths. */
export function importsOf(root, file) {
  const source = fs.readFileSync(path.join(root, file), 'utf8');
  const found = new Set();
  for (const match of source.matchAll(IMPORT_RE)) {
    const resolved = resolveImport(root, file, match[1] || match[2]);
    if (resolved) found.add(resolved);
  }
  return [...found];
}

/**
 * The layout files that apply to a route, root first. Next never imports these
 * from the page: it applies them by convention. Without seeding them, everything
 * a layout renders (the footer, the bottom nav, the support launcher) looks like
 * it is reached only by the route whose directory the layout sits in, and a
 * footer change redates the homepage alone.
 */
export function layoutsFor(route) {
  const parts = route === '/' ? [] : route.split('/').filter(Boolean);
  const dirs = [APP_DIR];
  for (let i = 1; i <= parts.length; i += 1) dirs.push(`${APP_DIR}/${parts.slice(0, i).join('/')}`);
  return dirs.flatMap((dir) => ['layout.tsx', 'template.tsx'].map((name) => `${dir}/${name}`));
}

/** How many routes reach each module, following imports out of each route's own files and layouts. */
export function reachByModule(root, routes) {
  const reachedBy = new Map();
  for (const route of routes) {
    const seen = new Set();
    const stack = [...ownFiles(root, route), ...layoutsFor(route)];
    while (stack.length) {
      const file = stack.pop();
      if (seen.has(file)) continue;
      if (!fs.existsSync(path.join(root, file))) continue;
      seen.add(file);
      if (!reachedBy.has(file)) reachedBy.set(file, new Set());
      reachedBy.get(file).add(route);
      for (const next of importsOf(root, file)) if (!seen.has(next)) stack.push(next);
    }
  }
  return reachedBy;
}

/** Files that render each route: its own directory, plus the modules only it reaches. */
export function routeFileSets(root, routes) {
  const reachedBy = reachByModule(root, routes);
  const sets = new Map();
  for (const route of routes) {
    const files = new Set(ownFiles(root, route));
    for (const [file, reached] of reachedBy) {
      if (reached.has(route) && reached.size === 1) files.add(file);
    }
    sets.set(route, [...files].sort());
  }
  return sets;
}
