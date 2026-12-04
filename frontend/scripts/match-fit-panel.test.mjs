import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { fitPanelEnabled, fitPanelReducer, FIT_INITIAL, cleanFitRows, fitKeyLabel, fitCardLine, fitWhySheet } from "../src/lib/match-fit-copy.mjs";

const panel = fs.readFileSync("src/components/FitMatchesPanel.tsx", "utf8");
const page = fs.readFileSync("src/app/(telugu)/matches/page-client.tsx", "utf8");

test("flag is exact-string opt-in", () => {
  for (const v of [undefined, "", "0", "true", "yes", " 1", "1 ", 1]) assert.equal(fitPanelEnabled(v), false, String(v));
  assert.equal(fitPanelEnabled("1"), true);
});

test("matches page mounts the panel only behind the flag", () => {
  assert.ok(page.includes("fitPanelEnabled(process.env.NEXT_PUBLIC_MATCH_FIT_UI_ENABLED) ? ("));
  assert.equal((page.match(/<FitMatchesPanel/g) || []).length, 1);
});

test("panel keeps Newest default, uses helpers, never builds sort itself", () => {
  assert.equal(FIT_INITIAL.choice, "newest");
  assert.ok(panel.includes('void load(myId, "newest")'));
  assert.ok(panel.includes("sortParam(pick)"));
  assert.ok(panel.includes("fitCardLine(") && panel.includes("fitWhySheet(") && panel.includes("hiddenCounterLine("));
  assert.ok(!/best_fit["']?\s*\)?\s*&sort/.test(panel));
});

test("percentage only comes from the why sheet, never the card line", () => {
  assert.ok(!/\.percent\b/.test(panel));
});

test("panel has no banned claims and no dangerouslySetInnerHTML", () => {
  assert.ok(!/perfect|best match|guarantee|dangerouslySetInnerHTML/i.test(panel));
  assert.ok(!/compatib/i.test(panel));
});

test("owner-only: only the member's own saved id is requested", () => {
  assert.ok(panel.includes('localStorage.getItem("tsap_id")'));
  assert.ok(panel.includes("encodeURIComponent(id)"));
});

const run = (...actions) => actions.reduce((s, a) => fitPanelReducer(s, a), FIT_INITIAL);
const resp = (ids, extra = {}) => ({ matches: ids.map((i) => ({ tsap_id: i, fit: { show_count: true, checked: 3, matched: 2, unknown: 0, percent: 66, checks: [] } })), ...extra });

test("race: stale Newest response cannot overwrite Best fit selection", () => {
  const s = run({ type: "start", seq: 1, choice: "newest" }, { type: "start", seq: 2, choice: "best_fit" },
    { type: "done", seq: 1, choice: "newest", data: resp(["A"]) });
  assert.equal(s.choice, "best_fit"); assert.equal(s.status, "loading"); assert.deepEqual(s.rows, []);
});

test("race: out-of-order same-choice responses keep the latest request only", () => {
  const s = run({ type: "start", seq: 1, choice: "best_fit" }, { type: "start", seq: 2, choice: "best_fit" },
    { type: "done", seq: 2, choice: "best_fit", data: resp(["NEW"], { hidden_not_listed: {} }) },
    { type: "done", seq: 1, choice: "best_fit", data: resp(["OLD"], { hidden_not_listed: {} }) });
  assert.deepEqual(s.rows.map((r) => r.tsap_id), ["NEW"]);
});

test("race: stale error after a good list does not show an error", () => {
  const s = run({ type: "start", seq: 1, choice: "newest" }, { type: "start", seq: 2, choice: "newest" },
    { type: "done", seq: 2, choice: "newest", data: resp(["A"]) }, { type: "error", seq: 1, choice: "newest" });
  assert.equal(s.status, "idle"); assert.equal(s.rows.length, 1);
});

test("rows are cleared the moment a new load starts", () => {
  const s = run({ type: "start", seq: 1, choice: "newest" }, { type: "done", seq: 1, choice: "newest", data: resp(["A", "B"]) },
    { type: "start", seq: 2, choice: "best_fit" });
  assert.deepEqual(s.rows, []);
});

test("malformed matches entries are dropped, never crash", () => {
  const bad = [null, undefined, 5, "x", [], {}, { tsap_id: "" }, { tsap_id: 7 }, { tsap_id: "OK1" }];
  assert.deepEqual(cleanFitRows(bad).map((r) => r.tsap_id), ["OK1"]);
  assert.deepEqual(cleanFitRows("nope"), []);
  const s = run({ type: "start", seq: 1, choice: "newest" }, { type: "done", seq: 1, choice: "newest", data: { matches: bad } });
  assert.equal(s.rows.length, 1);
  const e = run({ type: "start", seq: 1, choice: "newest" }, { type: "done", seq: 1, choice: "newest", data: { matches: "x" } });
  assert.equal(e.status, "error");
});

test("Best fit with the server flag off (no hidden_not_listed key) is marked unavailable", () => {
  const off = run({ type: "start", seq: 1, choice: "best_fit" }, { type: "done", seq: 1, choice: "best_fit", data: resp(["A"]) });
  assert.equal(off.fitAvailable, false);
  const on = run({ type: "start", seq: 1, choice: "best_fit" }, { type: "done", seq: 1, choice: "best_fit", data: resp(["A"], { hidden_not_listed: {} }) });
  assert.equal(on.fitAvailable, true);
  const newest = run({ type: "start", seq: 1, choice: "newest" }, { type: "done", seq: 1, choice: "newest", data: resp(["A"]) });
  assert.equal(newest.fitAvailable, true);
});

test("Telugu mode never shows raw English check keys", () => {
  for (const k of ["age", "castes", "marital_statuses", "districts", "diet", "gothram_exclude", "constructor", "zzz", "__proto__"]) {
    assert.ok(/[\u0c00-\u0c7f]/.test(fitKeyLabel(k, "te")), k);
    assert.ok(!/_/.test(fitKeyLabel(k, "en")), k);
  }
  const sheet = fitWhySheet({ show_count: true, checked: 1, matched: 1, percent: 100, checks: [{ key: "marital_statuses", status: "met" }] }, "te");
  assert.ok(sheet.rows[0]);
});

test("percent never reaches the card line for any input (mutant guard)", () => {
  for (const pct of [0, 50, 100, "75", null]) {
    const line = fitCardLine({ show_count: true, checked: 4, matched: 3, unknown: 0, percent: pct }, "en");
    assert.ok(!/%|\d+\s*percent/i.test(line), line);
  }
  assert.ok(panel.includes("useReducer(fitPanelReducer"));
});
