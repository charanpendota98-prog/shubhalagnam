import assert from "node:assert/strict";
import test from "node:test";
import { mergeMatchPages, teaserCardLines, teaserCardsFrom } from "../src/lib/match-results.mjs";

test("appends later search pages while suppressing duplicate profile IDs", () => {
  const first = [{ tsap_id: "MV-001", age: 28 }, { tsap_id: "MV-002", age: 30 }];
  const next = [{ tsap_id: "MV-002", age: 30 }, { tsap_id: "MV-003", age: 32 }];

  assert.deepEqual(mergeMatchPages(first, next), [
    { tsap_id: "MV-001", age: 28 },
    { tsap_id: "MV-002", age: 30 },
    { tsap_id: "MV-003", age: 32 },
  ]);
});

test("keeps rows without profile IDs instead of dropping possibly valid API results", () => {
  const emptyIdRow = { full_name: "Legacy profile without a public ID" };
  assert.deepEqual(mergeMatchPages([], [emptyIdRow, emptyIdRow]), [emptyIdRow, emptyIdRow]);
});

test("a signed-out search envelope yields the teaser cards it already carries", () => {
  const payload = {
    total: 1,
    signin_required: true,
    teaser: true,
    results: [{
      profile_for: "Parents", gender: "Bride", age: 29, marital_status: "Divorced",
      district: "Annamayya", state: "AP", has_photo: false, photo_url: "",
      boosted: false, has_voice: false, placement_label: "Featured profile", teaser: true,
    }],
  };
  const { count, cards } = teaserCardsFrom(payload);
  assert.equal(count, 1);
  assert.equal(cards.length, 1);
  assert.equal(cards[0].gender, "Bride");
  assert.equal(cards[0].age, 29);
  assert.equal(cards[0].district, "Annamayya");
});

test("a teaser card carries no identity field even when the payload grows one", () => {
  const payload = {
    total: 1,
    signin_required: true,
    results: [{
      gender: "Groom", age: 31, full_name: "Somebody Real", tsap_id: "MV123456",
      phone: "9876543210", photo_urls: ["/media/x.jpg"], district: "Guntur",
    }],
  };
  const { cards } = teaserCardsFrom(payload);
  assert.deepEqual(Object.keys(cards[0]).sort(), [
    "age", "boosted", "district", "gender", "has_photo", "has_voice",
    "marital_status", "profile_for", "state",
  ]);
  assert.equal(JSON.stringify(cards).includes("Somebody Real"), false);
  assert.equal(JSON.stringify(cards).includes("MV123456"), false);
});

test("a signed-in or malformed response yields no teaser cards", () => {
  assert.deepEqual(teaserCardsFrom({ total: 3, results: [{ tsap_id: "MV1" }] }), { count: 0, cards: [] });
  assert.deepEqual(teaserCardsFrom(null), { count: 0, cards: [] });
  assert.deepEqual(teaserCardsFrom({ signin_required: true, results: "nope" }), { count: 0, cards: [] });
});

test("the teaser count is the matching total, not the number of rows sent", () => {
  const payload = { total: 12, signin_required: true, results: [{ gender: "Bride", age: 27 }] };
  assert.equal(teaserCardsFrom(payload).count, 12);
  assert.equal(teaserCardsFrom(payload).cards.length, 1);
});

test("an age that is not a positive number is dropped, never printed as a dash", () => {
  const payload = { total: 2, signin_required: true, results: [{ age: "—" }, { age: 31 }] };
  const { cards } = teaserCardsFrom(payload);
  assert.equal(cards[0].age, null);
  assert.equal(cards[1].age, 31);
});

/**
 * The teaser card's language, asserted by script rather than by eye.
 *
 * This card got it wrong twice on the Telugu route: first the marital status, then the
 * district, both rendered in Latin because the signed-in card translated them and this
 * one did not. Neither was visible in a diff, and both were visible in one screenshot.
 * The assertion below is the machine version of that screenshot.
 *
 * WHAT IT DOES NOT COVER: meaning. A wrong Telugu word in telugu-data.ts passes, because
 * this checks which script the characters are in. The widowed forms come from that file
 * and still want a native reader's eye.
 */
const ALLOWED_ENGLISH = [];  // nothing on this card is allowed to stay Latin on the Telugu route

const FULL_ROW = {
  profile_for: "Parents", gender: "Bride", age: 29, marital_status: "Divorced",
  district: "Annamayya", state: "AP", has_photo: true, has_voice: true, boosted: true,
};

function cardText(lines) {
  return [lines.headline, lines.subline, ...lines.notes].join(" ");
}

test("the Telugu teaser card carries no Latin letters", () => {
  const text = cardText(teaserCardLines(FULL_ROW, "te"));
  const latin = (text.match(/[A-Za-z]+/g) || []).filter((word) => !ALLOWED_ENGLISH.includes(word));
  assert.deepEqual(latin, [], `Latin left on the Telugu card: ${latin.join(", ")} in "${text}"`);
});

test("the English teaser card carries no Telugu script", () => {
  const text = cardText(teaserCardLines(FULL_ROW, "en"));
  assert.equal(/[\u0C00-\u0C7F]/.test(text), false, `Telugu on the English card: "${text}"`);
});

test("every marital state the site lists has a Telugu rendering on the card", () => {
  for (const value of ["Pelli Kaledu", "Divorced", "Widow", "Widower", "Awaiting Divorce", "Separated"]) {
    const label = teaserCardLines({ gender: "Bride", marital_status: value }, "te").subline;
    assert.ok(label, `${value} produced no label`);
    assert.equal(/[A-Za-z]/.test(label), false, `${value} stayed Latin: ${label}`);
  }
});

test("a widowed card uses the word for the member's own gender", () => {
  assert.equal(teaserCardLines({ gender: "Bride", marital_status: "Widowed" }, "te").subline.split(" · ")[0], "వితంతువు");
  assert.equal(teaserCardLines({ gender: "Groom", marital_status: "Widowed" }, "te").subline.split(" · ")[0], "విధురుడు");
});

test("a card with no state does not acquire one", () => {
  const lines = teaserCardLines({ gender: "Bride", marital_status: "Divorced", district: "Guntur" }, "te");
  assert.equal(lines.subline.includes("తెలంగాణ"), false, `invented a state: "${lines.subline}"`);
});

test("the whole path, envelope to words, stays in one script", () => {
  const payload = { total: 1, signin_required: true, results: [FULL_ROW] };
  const { cards } = teaserCardsFrom(payload);
  const text = cardText(teaserCardLines(cards[0], "te"));
  assert.equal(/[A-Za-z]/.test(text), false, `Latin reached the card: "${text}"`);
});
