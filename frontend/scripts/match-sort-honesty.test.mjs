import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { readMatchPage } from "../src/lib/match-response.ts";
import { FIT_COPY } from "../src/lib/match-fit-copy.mjs";

const page = fs.readFileSync("src/app/(telugu)/matches/page-client.tsx", "utf8");

function envelope(extra = {}) {
  return {
    success: true,
    results: [{ tsap_id: "MV0001" }],
    total: 1,
    count: 1,
    offset: 0,
    limit: 24,
    ...extra,
  };
}

test("the page reads the order the server says it used", () => {
  const good = readMatchPage(envelope({ ranking_basis: "compatibility_score_v1", score_sort_ignored: false }), 0, 24);
  assert.equal(good.rankingBasis, "compatibility_score_v1");
  assert.equal(good.scoreSortIgnored, false);
});

test("a refused order is reported, not inferred from the sort alone", () => {
  const refused = readMatchPage(envelope({ ranking_basis: "creation_time_descending", score_sort_ignored: true }), 0, 24);
  assert.equal(refused.rankingBasis, "creation_time_descending");
  assert.equal(refused.scoreSortIgnored, true);
});

test("an older envelope without the fields reads as 'no claim', never as a refusal", () => {
  const plain = readMatchPage(envelope(), 0, 24);
  assert.equal(plain.rankingBasis, "");
  assert.equal(plain.scoreSortIgnored, false);
});

test("a malformed order field is rejected instead of guessed", () => {
  assert.throws(() => readMatchPage(envelope({ ranking_basis: 7 }), 0, 24));
  assert.throws(() => readMatchPage(envelope({ score_sort_ignored: "yes" }), 0, 24));
});

test("the sort control offers the order that exists, and Newest is still first", () => {
  const block = page.slice(page.indexOf("const SORTS = ["), page.indexOf("];", page.indexOf("const SORTS = [")) + 2);
  assert.ok(block.includes('{ v: "new"'));
  assert.ok(block.includes('{ v: "score"'));
  assert.ok(block.includes("FIT_COPY.en.sortBestFit") && block.includes("FIT_COPY.te.sortBestFit"));
  assert.ok(block.indexOf('"new"') < block.indexOf('"score"'));
  // The default is unchanged: Newest, not Best fit.
  assert.ok(page.includes('useState<string>("new")'));
});

test("a refused order is shown with the copy that already exists", () => {
  assert.ok(page.includes("sort === \"score\" && data.scoreSortIgnored === true"));
  assert.ok(page.includes("FIT_COPY.te.unavailable") && page.includes("FIT_COPY.en.unavailable"));
  assert.equal(FIT_COPY.en.unavailable, "This ordering is not available right now");
  assert.ok(FIT_COPY.te.unavailable.length > 0);
});

test("the notice is cleared when a read fails rather than left over stale", () => {
  const failBlock = page.slice(page.indexOf("setOrderUnavailable(false);"), page.indexOf("setOrderUnavailable(false);") + 120);
  assert.ok(failBlock.includes("setRequestError(true)"));
});

test("the audience the list used is read, and an impossible state is rejected", () => {
  const wider = readMatchPage(envelope({ audience: { applied: false, reason: "gender_unknown" } }), 0, 24);
  assert.equal(wider.audienceReason, "gender_unknown");
  const thin = readMatchPage(envelope({ audience: { applied: false, reason: "no_opposite_gender_profiles" } }), 0, 24);
  assert.equal(thin.audienceReason, "no_opposite_gender_profiles");
  const normal = readMatchPage(envelope({ audience: { applied: true, reason: "" } }), 0, 24);
  assert.equal(normal.audienceReason, "");
  assert.equal(readMatchPage(envelope(), 0, 24).audienceReason, "");
  assert.throws(() => readMatchPage(envelope({ audience: { applied: true, reason: "gender_unknown" } }), 0, 24));
  assert.throws(() => readMatchPage(envelope({ audience: { applied: false, reason: "because" } }), 0, 24));
  assert.throws(() => readMatchPage(envelope({ audience: { applied: "no", reason: "" } }), 0, 24));
});

test("a wider list is labelled in both languages, and never left as a bare list", () => {
  assert.ok(page.includes('audienceReason === "gender_unknown"'));
  assert.ok(page.includes('audienceReason === "no_opposite_gender_profiles"'));
  assert.ok(page.includes("not limited to the opposite gender"));
  assert.ok(page.includes("includes every profile you may see"));
  assert.ok(page.includes("NEEDS_TELUGU_REVIEW"));
});
