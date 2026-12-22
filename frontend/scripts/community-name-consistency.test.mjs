/**
 * One spelling per community, on every surface that renders a community name.
 *
 * /castes is the canonical surface: it is the page that already renders these names
 * in Telugu, the one a member reaches from the directory. Every other surface moves
 * to it, not the other way round. The decision is recorded in
 * docs/SUBCOMMUNITY-NAMES-ABSENCE-20261222.md's sibling note and in the patch that
 * introduced this guard.
 *
 * What the guard tolerates, on purpose: a surface may name FEWER communities than
 * /castes does (a channel called "Goud" against a hub called "Goud / Ediga"), because
 * a compound name and its parts are two true statements at different widths. What it
 * does not tolerate is the same community spelled two ways, which is the defect the
 * English-only copy work exists to remove and the one a typo reintroduces silently.
 *
 * Run: npm run test:community
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const SRC = join(here, "..", "src");
const CASTES_CLIENT = join(SRC, "app", "(telugu)", "castes", "castes-client.tsx");
const CHANNELS = join(SRC, "lib", "channels.ts");
const TELUGU_DATA = join(SRC, "lib", "telugu-data.ts");

const TELUGU = /[\u0C00-\u0C7F]/;
const words = (value) => String(value || "").split(/[•/]/).map((part) => part.trim()).filter(Boolean);

/** The hub table in castes-client.tsx: key -> what /castes prints for that hub. */
function hubTable() {
  const source = readFileSync(CASTES_CLIENT, "utf8");
  const table = new Map();
  for (const line of source.split("\n")) {
    const match = line.match(/^\s{2}([a-z_]+): \{ englishName: "([^"]*)", teluguName: "([^"]*)"/);
    if (match) table.set(match[1], { english: match[2], telugu: match[3] });
  }
  assert.ok(table.size > 15, `expected the hub table, found ${table.size} rows`);
  return table;
}

/** L3_CASTE channels: community key -> its title and bilingual description. */
function channelTitles() {
  const source = readFileSync(CHANNELS, "utf8");
  const out = new Map();
  let current = null;
  for (const line of source.split("\n")) {
    const key = line.match(/"key": "c_([a-z0-9_]+)_bride"/);
    if (key) { current = key[1]; continue; }
    if (!current) continue;
    const name = line.match(/^\s*"name": "([^"]*)"/);
    if (name && !out.has(current)) { out.set(current, { name: name[1] }); continue; }
    if (name) { out.get(current).name = name[1]; continue; }
    const desc = line.match(/^\s*"desc": "([^"]*)"/);
    if (desc && out.has(current)) { out.get(current).desc = desc[1]; current = null; }
  }
  assert.ok(out.size > 15, `expected the channel registry, found ${out.size} channels`);
  return out;
}

/** The Telugu half of a channel title: "Goud Brides | గౌడ వధువులు" -> "గౌడ". */
function channelTelugu(name) {
  const half = String(name || "").split("|")[1];
  if (!half) return "";
  return half.replace(/\s*(వధువులు|వరులు|వధువు|వరుడు)\s*$/, "").trim();
}

/** What /castes prints, following castes-client.tsx's own fallback chain. */
function renderedOnCastes(key, channel, table) {
  const meta = table.get(key);
  if (meta && meta.telugu) return meta.telugu;
  const head = String(channel?.desc || "").split("—")[0].trim();
  if (TELUGU.test(head)) return head;
  return "";
}

/** CASTE_NAMES.communities, the label map both the registration list and the cards read. */
function labelMap() {
  const source = readFileSync(TELUGU_DATA, "utf8");
  const start = source.indexOf('"communities": {');
  assert.notEqual(start, -1, "CASTE_NAMES.communities is missing from telugu-data.ts");
  const body = source.slice(start, source.indexOf("},", start));
  const map = new Map();
  for (const line of body.split("\n")) {
    const match = line.match(/^\s*"([^"]+)": "([^"]*)",/);
    if (match) map.set(match[1], match[2]);
  }
  assert.ok(map.size > 50, `expected the label map, found ${map.size} rows`);
  return map;
}

/** The registration list's own te value, which /castes renders in its registration view. */
function registrationLabels() {
  const source = readFileSync(TELUGU_DATA, "utf8");
  const map = new Map();
  for (const line of source.split("\n")) {
    const match = line.match(/en: "([^"]+)", te: "([^"]*)"/);
    if (match) map.set(match[1], match[2]);
  }
  return map;
}

const table = hubTable();
const channels = channelTitles();
const labels = labelMap();
const registration = registrationLabels();

test("every hub renders Telugu on /castes", () => {
  const english = [];
  for (const [key, channel] of channels) {
    if (!renderedOnCastes(key, channel, table)) english.push(key);
  }
  assert.deepEqual(english, [], "hubs falling back to the English route name");
});

test("no channel title spells a community differently from /castes", () => {
  const bad = [];
  for (const [key, channel] of channels) {
    const canonical = words(renderedOnCastes(key, channel, table));
    const title = words(channelTelugu(channel.name));
    for (const word of title) {
      if (!canonical.includes(word)) bad.push(`${key}: channel says ${word}, /castes says ${canonical.join(" • ")}`);
    }
  }
  assert.deepEqual(bad, [], "channel titles that disagree with /castes");
});

test("no label-map entry spells a community differently from /castes", () => {
  const bad = [];
  for (const [key, channel] of channels) {
    const canonical = words(renderedOnCastes(key, channel, table));
    const meta = table.get(key);
    const english = words(meta?.english || channel.name.split("|")[0].replace(/\s*(Brides|Grooms|Matrimony)$/i, ""));
    for (const name of english) {
      const value = labels.get(name);
      if (!value) continue;
      if (!canonical.includes(value)) bad.push(`${name}: label map says ${value}, /castes says ${canonical.join(" • ")}`);
    }
  }
  assert.deepEqual(bad, [], "label-map entries that disagree with /castes");
});

test("the registration list and the label map agree with each other", () => {
  const bad = [];
  for (const [name, value] of registration) {
    const mapped = labels.get(name);
    if (mapped && mapped !== value) bad.push(`${name}: registration says ${value}, label map says ${mapped}`);
  }
  assert.deepEqual(bad, [], "registration labels that disagree with the label map");
});
