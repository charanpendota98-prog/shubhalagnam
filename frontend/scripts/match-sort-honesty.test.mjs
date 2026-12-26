import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { readMatchPage } from "../src/lib/match-response.ts";
import { FIT_COPY, fitCardLine, listSubtitle } from "../src/lib/match-fit-copy.mjs";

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

test("the card shows the member's own count, and a blank field reads as not listed", () => {
  assert.ok(page.includes("fitCardLine(row.fit, lang)"));
  assert.ok(page.includes("fitCardLine") && page.includes("fitPanelEnabled") && page.includes("listSubtitle"), "the page imports the copy module it renders from");
  const line = FIT_COPY.en.cardLine(2, 3, 1);
  assert.equal(line, "2 matched of 3 checked, 1 not listed");
  assert.ok(!/does not match|mismatch|no match/i.test(line), "a blank field is unknown, never a refusal");
  // Under three confirmed choices, or with nothing checked, the card renders nothing
  // at all - the guard lives in fitCardLine, which is what the page calls, so a member
  // never reads "0 matched of 0 checked".
  assert.equal(fitCardLine({ matched: 0, checked: 0, unknown: 0, show_count: true }, "en"), "");
  assert.equal(fitCardLine({ matched: 2, checked: 3, unknown: 1, show_count: false }, "en"), "");
});

test("a row's fit summary survives the page parser untouched", () => {
  const row = { tsap_id: "MV0002", fit: { matched: 2, checked: 3, unknown: 1, differs: 0, show_count: true, percent: 66, checks: [] } };
  const parsed = readMatchPage({ success: true, results: [row], total: 1, count: 1, offset: 0, limit: 24 }, 0, 24);
  assert.deepEqual(parsed.rows[0].fit, row.fit);
});

test("a choice that excludes nobody is named on the preferences panel", () => {
  const me = fs.readFileSync("src/app/(telugu)/me/page-client.tsx", "utf8");
  assert.ok(me.includes("choice_effects"), "the panel reads the server's measurement");
  assert.equal((me.match(/setChoiceEffects\(data\.choice_effects/g) || []).length, 2, "read on load and after a save");
  assert.ok(me.includes("do not exclude anyone yet"));
  assert.ok(me.includes("fitKeyLabel(effect.key"), "choice names come from the site's own vocabulary");
  // Both languages, from the string the main agent approved for shipping; the choice
  // names come from the site's own vocabulary, so nothing new is coined.
  assert.ok(me.includes("ఈ ఎంపికలు ఇప్పుడు ఎవరినీ తొలగించడం లేదు"), "the Telugu sentence ships");
  assert.ok(me.includes('fitKeyLabel(effect.key, te ? "te" : "en")'), "names follow the page language");
  // A member with one or two choices sees no count anywhere, so the panel says why.
  assert.ok(me.includes("FIT_COPY.te.needThree") && me.includes("FIT_COPY.en.needThree"));
  // It names a choice; it never judges one.
  assert.ok(!/do not exclude anyone yet[^"]*(bad|wrong|poor|too wide|should)/i.test(me));
});

test("the subtitle never claims preferences over a list that did not use them", () => {
  // The false claim: this exact sentence used to render on every visit, over a
  // newest-first list, for every member. It may only appear when they were applied.
  assert.equal(listSubtitle({ applied: false, lang: "en", sortLabel: "Recently added" }), "Recently added");
  assert.equal(listSubtitle({ applied: false, lang: "te", sortLabel: "ఇటీవల జోడించినవి" }), "ఇటీవల జోడించినవి");
  assert.equal(listSubtitle({ applied: true, lang: "en", sortLabel: "Recently added" }), FIT_COPY.en.matchingPreferences);
  assert.equal(listSubtitle({ applied: true, lang: "te", sortLabel: "ఇటీవల జోడించినవి" }), FIT_COPY.te.matchingPreferences);
  // A member who changes the order must see the order she chose, not a stale claim.
  assert.equal(listSubtitle({ applied: false, lang: "en", sortLabel: "Most matched first" }), "Most matched first");
});

test("saved-but-unused preferences are a state the response carries", () => {
  const parsed = readMatchPage({ success: true, results: [], total: 0, count: 0, offset: 0, limit: 24,
    preferences_saved: true, preferences_used_in_ranking: false }, 0, 24);
  assert.equal(parsed.preferencesSaved, true);
  assert.equal(parsed.preferencesUsedInRanking, false);
  const used = readMatchPage({ success: true, results: [], total: 0, count: 0, offset: 0, limit: 24,
    preferences_saved: true, preferences_used_in_ranking: true }, 0, 24);
  assert.equal(used.preferencesUsedInRanking, true);
  // Absent fields are "not saved", never "used": a missing field must not become a claim.
  const missing = readMatchPage({ success: true, results: [], total: 0, count: 0, offset: 0, limit: 24 }, 0, 24);
  assert.equal(missing.preferencesSaved, false);
  assert.equal(missing.preferencesUsedInRanking, false);
});

test("the page says so, in both languages, and only while they are unused", () => {
  assert.ok(FIT_COPY.en.preferencesNotUsed.includes("not used"));
  assert.ok(FIT_COPY.te.preferencesNotUsed.length > 20, "the Telugu sentence ships");
  // ONE WORD FOR PREFERENCES, and it is the site's word. The page's button used the
  // English-derived word while the rest of the site says ప్రాధాన్యత 36 times; a
  // sentence that names the same thing two ways reads like a translation.
  assert.ok(!(page.match(/[\u0C00-\u0C7F]+/g) || []).some((t) => t.includes("ఫరెన")), "the button no longer uses the one-off word");
  assert.ok(page.includes("నా సేవ్ చేసిన ప్రాధాన్యతలు"), "the button uses the site's word");
  assert.ok(FIT_COPY.te.preferencesNotUsed.includes("ప్రాధాన్యత"));
  assert.ok(!(FIT_COPY.te.preferencesNotUsed.match(/[\u0C00-\u0C7F]+/g) || []).some((t) => t.includes("ఫరెన")), "one word in the sentence");
  assert.ok(FIT_COPY.te.preferencesNotUsed.includes("నా సేవ్ చేసిన ప్రాధాన్యతలు"), "quotes the real button");
  assert.ok(page.includes("prefsNotUsed && !prefApplied"), "hidden once the member applies them");
  assert.ok(page.includes("data.preferencesSaved && !data.preferencesUsedInRanking"), "the state comes from the response");
});

test("the three community states are told, not inferred by the page", () => {
  // "No bar" and "never answered" both arrive as an empty community filter, so a page
  // that works them out from the filter alone gets it wrong by construction.
  assert.ok(page.includes("data.community_state"), "the state comes from the response");
  assert.ok(page.includes('communityState === "no_bar"'));
  assert.ok(page.includes('communityState === "not_answered"'));
  assert.ok(FIT_COPY.en.communityNoBar && FIT_COPY.te.communityNoBar, "both languages");
  assert.ok(FIT_COPY.en.communityNotAnswered && FIT_COPY.te.communityNotAnswered, "both languages");
  // The one sentence a member in the unanswered state reads must not accuse her.
  assert.ok(!/fail|miss|incomplete|forgot/i.test(FIT_COPY.en.communityNotAnswered));
  // The filter mapping is unchanged: "no bar" and "not answered" still send no filter,
  // because in both of them nothing is being excluded.
  assert.ok(page.includes('caste: p.caste_no_bar ? "" : (p.castes || []).join(",")'));
  // Jathakam, never Porutham, anywhere in this area's copy.
  const strings = JSON.stringify(FIT_COPY);
  assert.ok(!strings.includes("పొరుత"));
});
