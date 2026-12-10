import { readFileSync } from "node:fs";
import { test } from "node:test";
import assert from "node:assert/strict";

const read = file => readFileSync(new URL(`../src/app/(telugu)/biodata/${file}`, import.meta.url), "utf8");
const studio = read("biodata-client.tsx");
const surfaces = read("biodata-document-surfaces.tsx");

test("biodata screen preview and fixed export are independently rendered", () => {
  const [preview, sheet] = surfaces.split("export function BiodataExportSheet");
  assert.match(preview, /export function BiodataPreview/);
  assert.match(preview, /id="biodata-canvas"[^>]*data-biodata-preview/);
  assert.match(sheet, /ref=\{sheetRef\} id="biodata-export-sheet"/);
  assert.doesNotMatch(sheet, /data-biodata-preview/);
  assert.match(studio, /<BiodataPreview\b/);
  assert.match(studio, /<BiodataExportSheet sheetRef=\{exportRef\}/);
  assert.match(studio, /const exportSheet = exportRef\.current;/);
  assert.match(studio, /await toJpeg\(exportSheet,/);
  assert.doesNotMatch(studio, /cloneNode\(/);
});
