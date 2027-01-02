// ssr-search-callers.mjs - enumerate the chunks that can spend the loopback bucket, and diff them
// against the committed list.
//
// WHY THIS EXISTS. A fetch issued by the Next server carries no visitor X-Forwarded-For, so the
// backend sees 127.0.0.1 and every visitor shares one anonymous bucket (20 requests a minute for
// the whole site). An edit that moves a browser fetch onto the server therefore does not cost one
// request per visitor - it spends a budget every visitor shares, and nothing in the build says so.
// That is how the community hub was found: every page after the twentieth rendered "count not
// available" in a busy minute. deploy/host/SSR-SEARCH-CALLERS.md explained it; this file makes the
// list a thing a gate can check.
//
// THE KEY IS THE MODULE PATH, NOT THE CHUNK FILENAME. Next names a chunk after the module it
// carries plus a content hash (<module>_<hash>._.js). The hash moves whenever the module's content
// moves, so a filename-keyed list goes stale on the next edit that touches the file - which is
// exactly the edit the list exists to catch. The module path survives a rebuild.
//
// THE COST OF THAT CHOICE, stated because it will look like a bug the first time: a module that is
// renamed or split reads as a removal plus an addition, and the gate fails. That is the correct
// answer - the set of callers really did change - and the fix is to regenerate the committed list
// in the same pull request, not to loosen the gate.
//
// A chunk whose filename carries no module path (Next emits a few shared chunks like _<hash>._.js)
// cannot be keyed that way, so it is counted rather than named. The gate fails if that count
// changes too, because a new unnamed caller is still a new caller.
//
// usage:
//   node scripts/ssr-search-callers.mjs --write   regenerate deploy/host/ssr-search-callers.json
//   node scripts/ssr-search-callers.mjs --check   fail on an addition or a removal
//   node scripts/ssr-search-callers.mjs --json    print the generated list, write nothing
// Options: --next <dir> (default .next), --committed <file>, --root <dir> (default the repo root).
// Run from frontend/, after `npm run build`, in CI. It needs a build, so it must never run on the
// box.

import { readdirSync, readFileSync, statSync, writeFileSync, existsSync } from 'node:fs';
import { join, relative, dirname, basename } from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = join(HERE, '..', '..');
const NEEDLE = '/api/search';

function arg(name, fallback) {
  const i = process.argv.indexOf(`--${name}`);
  return i >= 0 && process.argv[i + 1] && !process.argv[i + 1].startsWith('--') ? process.argv[i + 1] : fallback;
}

const NEXT_DIR = arg('next', join(process.cwd(), '.next'));
const COMMITTED = arg('committed', join(REPO_ROOT, 'deploy', 'host', 'ssr-search-callers.json'));

function walk(dir, out = []) {
  let entries;
  try {
    entries = readdirSync(dir, { withFileTypes: true });
  } catch {
    return out;
  }
  for (const e of entries) {
    const p = join(dir, e.name);
    if (e.isDirectory()) walk(p, out);
    else if (e.isFile() && e.name.endsWith('.js')) out.push(p);
  }
  return out;
}

// <module>_<hash>._.js -> <module>. The hash is the last one or two underscore-separated tokens
// that look like a content hash: lowercase alphanumeric, at least five characters, containing a
// digit. `tsx`, `[id]` and `biodata-client` do not match, which is what keeps them.
function stableKey(chunkPath) {
  let name = basename(chunkPath).replace(/\.js$/, '').replace(/\._$/, '');
  const tokens = name.split('_');
  let stripped = 0;
  while (tokens.length > 1 && stripped < 2) {
    const last = tokens[tokens.length - 1];
    // A content hash may carry a hyphen (07bcb-na902hr); `[id]`, `tsx` and `biodata-client` must
    // not match, so a digit is required as well as the length.
    if (/^[0-9a-z-]{5,}$/.test(last) && /[0-9]/.test(last)) {
      tokens.pop();
      stripped += 1;
    } else {
      break;
    }
  }
  while (tokens.length && tokens[tokens.length - 1] === '') tokens.pop();
  name = tokens.join('_');
  name = name.replace(/_(tsx|ts|js|mjs|jsx)$/, '.$1');
  // Next names a few shared chunks after a role rather than a module, e.g. [root-of-the-server].
  // Those names are stable across builds, so they are usable keys even with no hash stripped.
  if (/^\[/.test(name)) return { key: name, reason: null };
  if (stripped === 0) return { key: null, reason: 'no module path in the filename' };
  if (!name.includes('_') && !name.includes('/')) return { key: null, reason: 'no module path in the filename' };
  return { key: name.split('_').join('/'), reason: null };
}

function generate() {
  if (!existsSync(NEXT_DIR)) {
    return { error: `no build at ${NEXT_DIR}: run this after \`npm run build\`, never without one` };
  }
  const serverDir = join(NEXT_DIR, 'server');
  const files = walk(serverDir).filter((f) => {
    try {
      return readFileSync(f, 'utf8').includes(NEEDLE);
    } catch {
      return false;
    }
  });

  const named = new Map();
  const unnamed = [];
  for (const f of files) {
    const rel = relative(NEXT_DIR, f).split('\\').join('/');
    const { key } = stableKey(f);
    // No client/server-boundary field: Next does not leave a literal "use client" in the built
    // chunk, so any such flag would be a claim this instrument cannot support. The list is the
    // set of chunks in .next/server that reference the route; whether a given module executes
    // during render is a question for a reader, not for this gate.
    if (key) {
      if (!named.has(key)) named.set(key, { key, chunks: [] });
      named.get(key).chunks.push(rel);
    } else {
      unnamed.push(rel);
    }
  }

  const callers = [...named.values()]
    .map((c) => ({ ...c, chunks: c.chunks.sort() }))
    .sort((a, b) => a.key.localeCompare(b.key));

  return {
    about:
      'Chunks in .next/server that reference /api/search. A fetch issued by the Next server carries no visitor address, so it spends the anonymous bucket every visitor shares (20/min). Generated by frontend/scripts/ssr-search-callers.mjs from a build; never edit by hand.',
    key_rule:
      'Keyed on the module path carried in the chunk filename, not the filename itself: the content hash moves whenever the module is edited, the module path does not. A renamed or split module therefore reads as a removal plus an addition, which is correct.',
    unnamed_rule:
      'Chunks whose filename carries no module path are counted rather than named; the count is part of the comparison, because a new unnamed caller is still a new caller.',
    scope: '.next/server only. .next/static chunks are browser code and do not spend the loopback bucket.',
    callers,
    unnamed_count: unnamed.length,
    unnamed_chunks: unnamed.sort(),
  };
}

function compare(generated, committed) {
  const problems = [];
  const g = new Map(generated.callers.map((c) => [c.key, c]));
  const c = new Map((committed.callers || []).map((x) => [x.key, x]));
  for (const [key, entry] of g) {
    if (!c.has(key)) problems.push(`ADDED: ${key} now references /api/search on the server and is not in the committed list (chunks: ${entry.chunks.join(', ')})`);
  }
  for (const key of c.keys()) {
    if (!g.has(key)) problems.push(`REMOVED: ${key} is in the committed list but no built chunk carries it any more`);
  }
  if ((generated.unnamed_count || 0) !== (committed.unnamed_count || 0)) {
    problems.push(
      `COUNT: ${generated.unnamed_count} chunk(s) with no module path reference /api/search, the committed list says ${committed.unnamed_count}`
    );
  }
  return problems;
}

const mode = process.argv.includes('--write') ? 'write' : process.argv.includes('--check') ? 'check' : 'json';
const generated = generate();

if (generated.error) {
  // A gate that cannot see its subject must not pass. No build is a failure, not an empty list.
  console.error(`ssr-search-callers: ${generated.error}`);
  process.exit(2);
}

if (mode === 'json') {
  console.log(JSON.stringify(generated, null, 2));
  process.exit(0);
}

if (mode === 'write') {
  writeFileSync(COMMITTED, JSON.stringify(generated, null, 2) + '\n');
  console.log(
    `ssr-search-callers: wrote ${generated.callers.length} named caller(s) and ${generated.unnamed_count} unnamed chunk(s) to ${relative(REPO_ROOT, COMMITTED)}`
  );
  process.exit(0);
}

let committed;
try {
  committed = JSON.parse(readFileSync(COMMITTED, 'utf8'));
} catch (e) {
  console.error(`ssr-search-callers: cannot read the committed list at ${COMMITTED} (${e.message}). Run --write against a build and commit the result.`);
  process.exit(2);
}

const problems = compare(generated, committed);
if (problems.length) {
  console.error('ssr-search-callers: the server-side callers of /api/search do not match the committed list.');
  for (const p of problems) console.error(`  ${p}`);
  console.error('If the change is intended, run `node scripts/ssr-search-callers.mjs --write` and commit deploy/host/ssr-search-callers.json in the same pull request.');
  process.exit(1);
}
console.log(
  `ssr-search-callers: PASS - ${generated.callers.length} named caller(s) and ${generated.unnamed_count} unnamed chunk(s), identical to the committed list`
);
process.exit(0);
