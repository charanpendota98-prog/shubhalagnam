// Closing an account hides a profile and keeps the records. No member-facing
// surface may say otherwise, and none may say the credits go.
//
// Why this exists: /terms told a leaving member "data delete, credits forfeit" and
// the support bot told them "unused credits are forfeited". Both were false. The
// delete route (backend/main.py delete_user_account) removes no row, touches no
// file, and never reads or writes credits - it sets status, is_active, is_approved
// and the deleted_at/reason fields, revokes contact grants and closes open
// requests. A member reading the terms before they leave was told their data would
// be deleted and their credits would be gone, and neither happened.
//
// This is the guard so the claim cannot come back in a third place. It reads the
// sources a member reads, not the route: the terms page, the support bot's answer,
// the account page's receipt, and the two pages that describe deletion.
import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";

const read = (p) => fs.readFileSync(new URL(p, import.meta.url), "utf8");

const terms = read("../src/app/(telugu)/terms/page-client.tsx");
const bot = read("../../backend/support_kb.py");
const me = read("../src/app/(telugu)/me/page-client.tsx");
const privacy = read("../src/app/(telugu)/privacy/page-client.tsx");
const dataDeletion = read("../src/app/(telugu)/data-deletion/page-client.tsx");

const SURFACES = {
  "terms page": terms,
  "support bot": bot,
  "account page": me,
  "/privacy": privacy,
  "/data-deletion": dataDeletion,
};

// Claims that are false of the code, in the words a member would read.
const FALSE_CLAIMS = [
  { name: "credits are forfeited on close", pattern: /credits?\s+(?:are|will be|get|is)\s+forfeit/i },
  { name: "credits forfeit (terse form)", pattern: /credits\s+forfeit/i },
  { name: "credits are lost (Telugu)", pattern: /credits\s+పోతాయి/ },
  { name: "data delete (terse form)", pattern: /data delete\s*[,)]/i },
  { name: "your data is deleted", pattern: /your data (?:is|will be|has been) (?:deleted|erased)/i },
  { name: "the account is erased", pattern: /account (?:is|will be) (?:deleted|erased)/i },
  { name: "records are deleted", pattern: /records? (?:are|will be) (?:deleted|erased)/i },
];

test("no member-facing surface says the data is deleted or the credits are forfeited on close", () => {
  for (const [label, source] of Object.entries(SURFACES)) {
    for (const claim of FALSE_CLAIMS) {
      assert.ok(
        !claim.pattern.test(source),
        `${label} claims "${claim.name}", and the delete route does neither: it keeps every record and never touches credits.`,
      );
    }
  }
});

test("the terms say what closing actually does, in both languages", () => {
  // The three true facts, and the one thing it is not.
  assert.match(terms, /closing takes your profile out of\s+public search and keeps your records/i,
    "the English terms no longer say closing hides the profile and keeps the records");
  assert.match(terms, /unused credits stay on the account/i,
    "the English terms no longer say the credits stay");
  assert.match(terms, /ఖాతాను మూసివేయాలంటే/, "the Telugu terms lost the close instruction");
  assert.match(terms, /రికార్డులు మా దగ్గర ఉంటాయి/, "the Telugu terms no longer say the records are kept");
  assert.match(terms, /credits ఖాతాలోనే ఉంటాయి/, "the Telugu terms no longer say the credits stay");
  assert.match(terms, /separate request/i, "the English terms no longer separate erasure from closing");
  assert.match(terms, /వేరే అభ్యర్థన/, "the Telugu terms no longer separate erasure from closing");
});

test("the support bot keeps the honest part and drops the false part", () => {
  assert.match(bot, /does not erase every stored record/,
    "the bot no longer tells the member that closing keeps the records");
  assert.match(bot, /అన్ని stored records erase అవ్వవు/,
    "the Telugu bot answer no longer says the records are kept");
  assert.match(bot, /unused credits stay on the account/,
    "the bot no longer says the credits stay");
  assert.match(bot, /credits ఖాతాలోనే ఉంటాయి/,
    "the Telugu bot answer no longer says the credits stay");
});

test("the account page's receipt says hidden, not deleted", () => {
  assert.match(me, /Your profile has been hidden\./, "the receipt stopped saying the profile is hidden");
  assert.match(me, /మీ ప్రొఫైల్ ఆపేశాం\./, "the Telugu receipt stopped saying the profile is hidden");
  assert.ok(
    !/setDeleteSuccessResult[\s\S]{0,400}?(?:deleted|erased)/i.test(me.slice(me.indexOf("const handleDeleteAccount"), me.indexOf("const handleDeleteAccount") + 2500)),
    "the delete success path now reports the account as deleted or erased",
  );
});

test("the erasure promise is a separate request, pointed at the route that works", () => {
  // The promise has to stay on the pages that describe deletion, and it has to name
  // the route a member can actually reach: the support panel's Talk to a person tab,
  // which files a ticket the control panel reads. The public mailbox is not offered
  // here - it hard-bounced in November, and a member leaving a site will pick email
  // over a form because it feels formal, so the broken route would be the one used.
  assert.match(privacy, /erasure request/, "/privacy no longer mentions an erasure request");
  assert.match(dataDeletion, /erasure request/, "/data-deletion no longer mentions an erasure request");

  const erasureLines = (source) =>
    source.split("\n").filter((line) => /Erasure|Erase:|erasure request/.test(line)).join("\n");

  for (const [label, source] of [["/privacy", privacy], ["/data-deletion", dataDeletion]]) {
    const text = erasureLines(source);
    assert.match(text, /Talk to a person/, `${label} does not name the support form a member can reach`);
    assert.ok(!/privacy contact/i.test(text), `${label} still sends the member to a privacy contact`);
    assert.ok(!/by email|\u0c07\u0c2e\u0c46\u0c2f\u0c3f\u0c32/.test(text), `${label} still sends the member to email`);
  }

  // The bot's answer follows the same rule: the form, not the mailbox.
  const botCard = bot.slice(bot.indexOf('C("account_delete"'), bot.indexOf('C("account_delete"') + 1200);
  assert.match(botCard, /\{\{SUPPORT_FORM\}\}/, "the bot answer no longer names the support form");
  assert.ok(!/\{\{SUPPORT_EMAIL\}\}/.test(botCard), "the bot answer still offers the public mailbox");
});
