import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { englishRatio, extractTeluguSlots, isNonCopy } from "./i18n-audit.mjs";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const APP = path.resolve(HERE, "../src/app/(telugu)");
const TELUGU_SCRIPT = /[\u0C00-\u0C7F]/;
const MAX_ENGLISH_RATIO = 0.6;
const MIN_WORDS = 4;

function routePages(dir = APP) {
  const found = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      found.push(...routePages(full));
    } else if (entry.name === "page.tsx") {
      const relative = path.relative(APP, path.dirname(full));
      // The catch-all is the localized not-found fallback, not a content route.
      if (relative.split(path.sep).includes("[...missing]")) continue;
      const route = relative === "." ? "/" : `/${relative.split(path.sep).join("/")}`;
      found.push({ route, directory: path.dirname(full) });
    }
  }
  return found.sort((a, b) => a.route.localeCompare(b.route));
}

function lineAt(source, index) {
  let line = 1;
  for (let i = 0; i < index; i++) if (source.charCodeAt(i) === 10) line++;
  return line;
}

function inspectRoute({ route, directory }) {
  const files = fs.readdirSync(directory, { withFileTypes: true })
    .filter((entry) => entry.isFile() && entry.name.endsWith(".tsx"))
    .map((entry) => path.join(directory, entry.name))
    .sort();
  const slots = [];
  for (const file of files) {
    const source = fs.readFileSync(file, "utf8");
    for (const slot of extractTeluguSlots(source)) {
      const ratio = englishRatio(slot.text);
      slots.push({
        ...slot,
        file: path.relative(path.resolve(HERE, ".."), file).split(path.sep).join("/"),
        line: lineAt(source, slot.index),
        ratio,
      });
    }
  }
  const pageCopy = englishRatio(slots.map((slot) => slot.text).filter((text) => !isNonCopy(text)).join(" "));
  const offendingSlots = slots.filter((slot) =>
    TELUGU_SCRIPT.test(slot.text) &&
    slot.ratio.total >= MIN_WORDS &&
    slot.ratio.ratio > MAX_ENGLISH_RATIO,
  );
  return { route, slots, pageCopy, offendingSlots };
}

test("English ratio stays below the audit threshold in real Telugu route files", () => {
  const pages = routePages();
  assert.ok(pages.length > 0, `No page.tsx routes were found under ${APP}`);
  const measured = pages.map(inspectRoute);
  const slotCount = measured.reduce((sum, page) => sum + page.slots.length, 0);
  assert.ok(slotCount > 0, "No bilingual Telugu slots were measured in the Telugu router tree");

  const failures = measured.flatMap((page) => page.offendingSlots.map((slot) => ({ page, slot })));
  const details = failures.map(({ page, slot }) =>
    `${page.route} | ${slot.file}:${slot.line} (${slot.shape}) | ${JSON.stringify(slot.text)} | ${slot.ratio.ratio.toFixed(2)} (${slot.ratio.english}/${slot.ratio.total}); route aggregate ${page.pageCopy.ratio.toFixed(3)} (${page.pageCopy.english}/${page.pageCopy.total})`,
  );
  assert.equal(
    failures.length,
    0,
    `Telugu copy exceeds the existing 0.60 English-ratio limit (minimum ${MIN_WORDS} words):\n${details.join("\n")}`,
  );
});

export { inspectRoute, routePages };
