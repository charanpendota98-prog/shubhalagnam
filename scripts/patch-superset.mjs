/**
 * Is the patch that came back a superset of the patch that went out?
 *
 * A returned patch is compared with the sent one per file and per added line, counted as a
 * multiset. A line the sent patch added that the returned patch does not add is a dropped
 * hunk, whatever the patch's length says: a re-cut can drop a hunk and still be longer.
 *
 * This is the check entry 30 of docs/agent-procedures/027 asks for. It compares patches,
 * not trees; scripts/gate-record.mjs answers the tree question.
 *
 *   node --test scripts/patch-superset.test.mjs
 */

export function parsePatch(text) {
  const files = [];
  let current = null;
  let hunk = null;
  for (const raw of String(text).split("\n")) {
    if (raw.startsWith("+++ ")) {
      const path = raw.slice(4).trim().replace(/^b\//, "");
      if (path === "/dev/null") { current = null; hunk = null; continue; }
      current = { path, hunks: [] };
      files.push(current);
      hunk = null;
      continue;
    }
    if (raw.startsWith("--- ")) continue;
    if (raw.startsWith("@@")) {
      if (!current) throw new Error(`a hunk header before any file header: ${raw}`);
      hunk = { header: raw.trim(), added: [] };
      current.hunks.push(hunk);
      continue;
    }
    if (hunk && raw.startsWith("+")) hunk.added.push(raw.slice(1));
  }
  return files;
}

export function comparePatches(sentText, returnedText) {
  const sent = parsePatch(sentText);
  const back = parsePatch(returnedText);
  if (sent.length === 0) throw new Error("the sent patch names no file");
  const byPath = new Map(back.map((file) => [file.path, file]));
  const problems = [];
  for (const file of sent) {
    const other = byPath.get(file.path);
    if (!other) {
      problems.push(`${file.path}: the file is missing from the returned patch`);
      continue;
    }
    const available = new Map();
    for (const hunk of other.hunks) {
      for (const line of hunk.added) available.set(line, (available.get(line) || 0) + 1);
    }
    for (const hunk of file.hunks) {
      for (const line of hunk.added) {
        const left = available.get(line) || 0;
        if (left === 0) problems.push(`${file.path} ${hunk.header}: dropped added line ${JSON.stringify(line)}`);
        else available.set(line, left - 1);
      }
    }
  }
  return { ok: problems.length === 0, problems, files: sent.length };
}
