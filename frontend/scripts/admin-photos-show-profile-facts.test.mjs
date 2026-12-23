// The photo review card must show the facts that would make the decision wrong.
//
// Eight of nineteen queued registrations said Bride while the name and the
// photograph were a man's. The card carried a first name, an id and image
// statistics, so a reviewer judged a face and approved a record whose gender they
// had never been shown. The row now carries gender, age, district and the reason an
// approval would be refused, and the card shows them beside the photo.
//
// Both halves are pinned here: the payload that feeds the card, and the card that
// renders it. A payload nobody renders, or a card rendering fields nobody sends,
// leaves the reviewer exactly where they were.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = new URL("..", import.meta.url).pathname;
const card = fs.readFileSync(
  path.join(root, "src/app/(telugu)/admin/photos/photos-client.tsx"),
  "utf8",
);
const backend = fs.readFileSync(path.join(root, "../backend/main.py"), "utf8");

test("the queue row carries the profile facts a reviewer has to read", () => {
  assert.match(
    backend,
    /_facts = \{"gender": str\(u\.get\("gender", ""\)\),\s*\n\s*"age": u\.get\("age"\),\s*\n\s*"district": str\(u\.get\("district", ""\)\),\s*\n\s*"gender_review": _gender_review_block\(u\)\}/,
    "the photo queue must send gender, age, district and the gender hold reason",
  );
  assert.match(backend, /q\.append\(\{"kind": "photo", "tsap_id": u\.get\("tsap_id"\), "name": _first, \*\*_facts,/, "the photo row must spread those facts");
  assert.match(backend, /q\.append\(\{"kind": "selfie", "tsap_id": u\.get\("tsap_id"\), "name": _first, \*\*_facts,/, "the selfie row must spread them too");
});

test("the card declares and renders those facts", () => {
  assert.match(card, /gender\?: string; age\?: number \| string \| null; district\?: string; gender_review\?: string;/, "the item type must name the fields");
  assert.match(card, /text\(it\.gender\)/, "the card must render the stored gender");
  assert.match(card, /text\(it\.district\)/, "the card must render the district");
  assert.match(card, /\$\{it\.age\}/, "the card must render the age");
});

test("a row waiting on the member's own gender confirmation says so on the card", () => {
  assert.match(card, /\{text\(it\.gender_review\) && \(/, "the hold must be conditional, not printed on every row");
  assert.match(card, /Gender needs confirming/, "and it must say what it is in English");
  assert.match(card, /లింగం నిర్ధారణ పెండింగ్/, "and in Telugu");
});

test("a row with no facts does not invent them", () => {
  assert.match(
    card,
    /Profile facts not in this row/,
    "an older row without the fields must say so rather than render an empty line or a guess",
  );
});
