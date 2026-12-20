// The control must say what it will do in the state the member is in.
// "Hide profile" on a pending member was the same class of mistake as the badge
// reading a field the endpoint never sent: the label described a privacy action,
// while the control actually withdraws a submission from the review queue
// (status goes to deleted, the profile leaves the pending queue, and restore puts
// it back). This maps state to the label that control must carry.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const root = new URL("..", import.meta.url).pathname;
const page = fs.readFileSync(path.join(root, "src/app/(telugu)/me/page-client.tsx"), "utf8");

test("a pending member is offered a withdraw, not a hide", () => {
  assert.ok(page.includes('"Withdraw from review"'), "missing English label: Withdraw from review");
  assert.ok(page.includes("రివ్యూ నుంచి తీసుకోండి"), "missing Telugu label: రివ్యూ నుంచి తీసుకోండి");
  assert.match(
    page,
    /visibility === "pending"\s*\n?\s*\? \(te \? "రివ్యూ నుంచి తీసుకోండి" : "Withdraw from review"\)/,
    "the withdraw label must be the one a pending member sees",
  );
});

test("an approved, visible member still sees the hide control unchanged", () => {
  assert.ok(page.includes('"Hide profile"'), "the hide label must survive for the state where hiding is what happens");
  assert.ok(page.includes("ప్రొఫైల్ దాచు"), "and its Telugu");
  assert.match(
    page,
    /: \(te \? "ప్రొఫైల్ దాచు" : "Hide profile"\)\}/,
    "the hide label is the fallback for the states where the control really hides",
  );
});

test("the footer trigger only appears where hiding is what it does", () => {
  assert.match(
    page,
    /\{visibility === "visible" && \(\s*\n\s*<button[^]*?setShowDeleteModal\(true\)/,
    "the footer hide trigger must be limited to the visible state; a pending member's footer says hide while the control withdraws",
  );
});

test("a rejected member is offered neither control", () => {
  const rejectedGate = /\{myId && visibility !== "rejected" && visibility !== "draft" && \(\s*\n\s*<button/.test(page);
  assert.ok(rejectedGate, "the header control must stay gated on the rejected state");
});
