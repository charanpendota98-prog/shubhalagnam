/**
 * A Telugu sentence must not carry another Indic script inside it.
 *
 * Found by a probe pasting a live error body into a report: POST /api/auth/reset
 * answered a member with "மుందు password reset OTP పంపండి" - a Tamil word inside a
 * Telugu sentence, because the Telugu "ముందు" and the Tamil "முந்து" look close
 * enough to survive a copy-paste. Cherry judges by look and feel, and a Telugu
 * speaker reads a Tamil word the way an English speaker reads a Hindi one.
 *
 * The rule is a shape rather than a list: this product's copy is Telugu and
 * English, so a Tamil (U+0B80-U+0BFF) or Kannada (U+0C80-U+0CFF) codepoint in a
 * source file is a paste error. If a real second language is ever added, exempt
 * it here explicitly and name the file - do not widen the rule to any non-Telugu
 * script, or it stops meaning anything.
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { dirname, extname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const repo = join(here, '..', '..');
const SCANNED = [join(repo, 'frontend', 'src'), join(repo, 'backend')];
const EXTENSIONS = new Set(['.ts', '.tsx', '.mjs', '.js', '.py']);
const SKIP_DIRS = new Set(['node_modules', '.next', '__pycache__', 'venv', '.git']);

const TAMIL = /[\u0B80-\u0BFF]/;
const KANNADA = /[\u0C80-\u0CFF]/;

function walk(dir, out = []) {
  for (const name of readdirSync(dir)) {
    if (SKIP_DIRS.has(name)) continue;
    const full = join(dir, name);
    const info = statSync(full);
    if (info.isDirectory()) walk(full, out);
    else if (EXTENSIONS.has(extname(name))) out.push(full);
  }
  return out;
}

test('no source file carries Tamil or Kannada codepoints', () => {
  const hits = [];
  for (const root of SCANNED) {
    for (const file of walk(root)) {
      const lines = readFileSync(file, 'utf8').split('\n');
      lines.forEach((line, index) => {
        if (TAMIL.test(line) || KANNADA.test(line)) {
          const script = TAMIL.test(line) ? 'Tamil' : 'Kannada';
          hits.push(`${file.slice(repo.length + 1)}:${index + 1} (${script})`);
        }
      });
    }
  }
  assert.deepEqual(hits, [], `a non-Telugu Indic script appears in the copy: ${hits.join(', ')}`);
});
