import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { fitPanelEnabled, fitPanelReducer, FIT_INITIAL, cleanFitRows, fitKeyLabel, fitCardLine, fitWhySheet, fitRowView, includeParam } from "../src/lib/match-fit-copy.mjs";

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
  assert.ok(panel.includes("fitRowView(") && panel.includes("hiddenCounterLine("));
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

test("panel renders rows only from fitRowView fields (card line cannot be rebuilt in JSX)", () => {
  assert.ok(panel.includes("fitRowView(r, choice, st.fitAvailable, l)"));
  assert.ok(panel.includes("{v.line}"));
  assert.ok(!panel.includes("fitCardLine") && !panel.includes("fitWhySheet"));
  assert.ok(!/\.percent\b|\bfit\./.test(panel), "panel must not read fit data directly");
  assert.equal((panel.match(/percentLine/g) || []).length, 2);
});

test("row view: line has no percent; percent only in why; note needs a fit object; href encoded", () => {
  const fit = { show_count: true, checked: 4, matched: 3, unknown: 1, percent: 75, checks: [{ key: "diet", status: "met" }] };
  const v = fitRowView({ tsap_id: "A1", fit }, "best_fit", true, "en");
  assert.equal(v.line, "3 of your 4 choices match · this profile left 1 blank");
  assert.ok(!/%/.test(v.line) && /75%/.test(v.why.percentLine));
  assert.equal(fitRowView({ tsap_id: "A1" }, "best_fit", true, "en").note, "");
  assert.equal(fitRowView({ tsap_id: "A1", fit: { show_count: false } }, "best_fit", true, "en").note.length > 0, true);
  assert.equal(fitRowView({ tsap_id: "A1", fit }, "newest", true, "en").line, "");
  assert.equal(fitRowView({ tsap_id: "A1", fit }, "best_fit", false, "en").line, "");
  assert.equal(fitRowView({ tsap_id: "A1/../x?y=1" }, "newest", true).href, "/search/A1%2F..%2Fx%3Fy%3D1");
  for (const bad of [null, undefined, 5, "x", []]) fitRowView(bad, "best_fit", true, "en");
});

test("no ES2022 Object.hasOwn in shipped frontend code", () => {
  assert.ok(!/Object\.hasOwn\(/.test(fs.readFileSync("src/lib/match-fit-copy.mjs", "utf8")));
  assert.ok(!/Object\.hasOwn\(/.test(panel));
});

test("panel never mentions percent outside percentLine (destructure bypass guard)", () => {
  assert.ok(!/percent(?!Line)/i.test(panel), "panel must not handle a bare percent value");
});

test("include-these is opt-in, Best fit only, and never leaks into Newest", () => {
  assert.equal(includeParam("newest", true), "");
  assert.equal(includeParam("best_fit", false), "");
  assert.equal(includeParam("best_fit", true), "1");
  assert.ok(panel.includes("includeParam(pick, wantInclude)"));
  assert.ok(panel.includes("include_hidden="));
});

test("a response for the other include state cannot overwrite the list", () => {
  const on = run({ type: "start", seq: 1, choice: "best_fit", include: true });
  const stale = fitPanelReducer(on, { type: "done", seq: 1, choice: "best_fit", include: false, data: resp(["OLD"], { hidden_not_listed: {} }) });
  assert.deepEqual(stale.rows, []);
  assert.equal(stale.status, "loading");
  const fresh = fitPanelReducer(on, { type: "done", seq: 1, choice: "best_fit", include: true, data: resp(["NEW"], { hidden_not_listed: { age: 2 } }) });
  assert.deepEqual(fresh.rows.map((r) => r.tsap_id), ["NEW"]);
  assert.deepEqual(fresh.hidden, { age: 2 });
  assert.equal(fresh.include, true);
  assert.equal(FIT_INITIAL.include, false);
});

test("an unlisted row says what is missing and carries no count", () => {
  const row = { tsap_id: "A1", fit: { unlisted: ["age", "castes"], show_count: false, checks: [] } };
  const v = fitRowView(row, "best_fit", true, "en");
  assert.equal(v.line, "");
  assert.equal(v.why, null);
  assert.equal(v.note, "Left blank: Age, Community");
  const te = fitRowView(row, "best_fit", true, "te");
  assert.ok(/[\u0c00-\u0c7f]/.test(te.note));
  const odd = fitRowView({ tsap_id: "A2", fit: { unlisted: ["zzz", 5, ""] } }, "best_fit", true, "en");
  assert.equal(odd.note, "Left blank: Other");
});
