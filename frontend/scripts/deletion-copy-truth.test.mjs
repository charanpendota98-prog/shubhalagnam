// The deletion copy and the deletion endpoints must describe the same acts.
//
// Two member-facing actions exist now, and this guard keeps each sentence tied to
// the code behind it:
//   HIDE PROFILE closes the listing and keeps the record — the member can sign in
//   again and show it again.
//   DELETE MY ACCOUNT erases the person after a stated 14-day window — the sweep in
//   backend/main.py (_erase_account_now) unlinks the photographs, and the profile
//   row keeps only an opaque id.
// If either side moves, this fails and names the sentence that has to change with
// it. A guard that pins prose locks in a lie as easily as a truth, so each test
// below pins a fact that is checkable against the code it names.
import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";

const api = fs.readFileSync(new URL("../../backend/main.py", import.meta.url), "utf8");
const erasureModule = fs.readFileSync(new URL("../../backend/erasure.py", import.meta.url), "utf8");
const supportKb = fs.readFileSync(new URL("../../backend/support_kb.py", import.meta.url), "utf8");
const safetySource = fs.readFileSync(new URL("../../backend/safety.py", import.meta.url), "utf8");
const read = (p) => fs.readFileSync(new URL(p, import.meta.url), "utf8");
const refund = read("../src/app/(telugu)/refund/page-client.tsx");
const privacy = read("../src/app/(telugu)/privacy/page-client.tsx");
const dataDeletion = read("../src/app/(telugu)/data-deletion/page-client.tsx");
const accountPage = read("../src/app/(telugu)/me/page-client.tsx");

function endpoint(name) {
  const start = api.indexOf(`def ${name}(`);
  assert.ok(start > 0, `${name} not found in backend/main.py`);
  const next = api.indexOf("\n@app.", start);
  assert.ok(next > start, `could not find the end of ${name}`);
  return api.slice(start, next);
}

function functionBody(name) {
  const start = api.indexOf(`def ${name}(`);
  assert.ok(start > 0, `${name} not found in backend/main.py`);
  const next = api.indexOf("\ndef ", start + 1);
  return api.slice(start, next > start ? next : undefined);
}

const del = endpoint("delete_user_account");
const sweep = functionBody("_erase_account_now");
const restore = endpoint("restore_profile_visibility");

test("hide still keeps the media, so the hide copy may say it is kept", () => {
  // The hide path must not unlink anything: it is the action that retains data.
  for (const pattern of [/os\.remove\(/, /\.unlink\(/, /shutil\.rmtree/, /purge_media/]) {
    assert.ok(
      !pattern.test(del),
      `delete_user_account itself now erases stored files (${pattern}). Erasure belongs to the sweep; if the hide path starts deleting, the copy on /privacy and /data-deletion that says photo files are kept becomes false.`,
    );
  }
  assert.match(del, /preserved like other account records/);
});

test("the erasure sweep really removes the files the copy says it removes", () => {
  assert.match(sweep, /os\.remove\(/, "the erasure sweep no longer unlinks stored files");
  assert.match(sweep, /ERASURE\.media_files_for/, "the sweep no longer finds this member's media");
  assert.match(erasureModule, /KEEP_FIELDS/, "the erasure module no longer decides which fields survive");
  assert.match(erasureModule, /def blank_profile/, "the profile-blanking step is gone");
  for (const [name, source] of [["privacy", privacy], ["data-deletion", dataDeletion]]) {
    assert.ok(
      /photograph|photo file|ఫోటో/i.test(source),
      `${name} no longer mentions photographs, so the member is not told what is erased`,
    );
  }
});

// This test was inserted inside the one above when the branch was rebased on 2026-12-23: its
// closing brace was consumed and the file no longer parsed, which nothing caught because the
// branch never reached a gate. It stands on its own here.
test("a deleted profile can be shown again, so the copy may not say permanent", () => {
  assert.match(del, /user\["hidden_from_status"\] = user\.get\("status"\)/);
  const restore = endpoint("restore_profile_visibility");
  assert.match(restore, /status not in \{"deleted", "married_fixed", "hidden"\}/);
  // The landing state is written in one place now, because the member's own restore and a
  // staff release of a hold must land in the same spot. The pin follows the call.
  assert.match(restore, /_clear_hidden_state\(user\)/);
  const clear = endpoint("_clear_hidden_state");
  // The landing rule moved into safety.py when the appeal reinstatement became its third
  // caller: main's helper, the member's restore and a moderator's reinstatement all delegate,
  // and the rule itself is pinned where it now lives.
  assert.match(clear, /safety\.clear_hidden_state\(user\)/, "the helper must delegate, not carry a second copy");
  assert.match(
    safetySource,
    /user\["status"\] = prior_status if prior_status in \{"active", "approved"\}/,
    "the landing rule is gone from safety.clear_hidden_state",
  );
});

test("a hidden profile can be shown again, an erased one cannot", () => {
  assert.match(restore, /ERASURE\.is_erased\(user\)/, "restore no longer refuses an erased account");
  assert.match(restore, /ERASURE\.cancel\(user\)/, "restore no longer cancels a scheduled erasure");
  assert.match(restore, /"deleted"/, "restore no longer accepts a hidden (deleted) profile");
  assert.match(restore, /hidden_from_status/, "restore no longer reads the recorded prior status");
});

test("the delete endpoint does not claim the record is kept", () => {
  assert.ok(
    !/does not erase all profile, payment, audit, or archive records/.test(del),
    "delete_user_account still tells the member that delete keeps every record",
  );
  assert.match(del, /ERASURE\.begin\(user\)/, "the delete intent no longer schedules an erasure");
});

// The four facts a member is told, in both locales, on both pages. Each is
// checkable against the endpoint named beside it.
const FACTS = {
  hideKeepsFiles: {
    en: "photo files",
    te: "ఫోటో ఫైళ్లు",
    why: "a hide keeps the uploaded files (delete_user_account preserves them)",
  },
  hideIsReversible: {
    en: "sign in again",
    te: "sign in చేసి",
    why: "a hide is reversible by the member (restore_profile_visibility)",
  },
  deleteIsSelfService: {
    en: "Delete my account",
    te: "Delete my account",
    why: "the account page offers the erasure (me/page-client.tsx posts intent delete)",
  },
  deleteIsFinal: {
    en: "cannot be undone",
    te: "తిరిగి పొందడం సాధ్యం కాదు",
    why: "erasure is not reversible after it runs",
  },
  paymentIsKept: {
    en: "payment",
    te: "payment",
    why: "payment rows are kept for the statutory period",
  },
  backupsAreStated: {
    en: "the deletion is applied again automatically",
    te: "తొలగింపు స్వయంచాలకంగా మళ్లీ వర్తించబడుతుంది",
    why: "a backup can still hold the data until it rotates, and a restore re-applies the deletion",
  },
  graceIsStated: {
    en: "14 days",
    te: "14 రోజుల",
    why: "the grace window is stated, not discovered",
  },
};

test("both pages state the same facts in both locales", () => {
  for (const [name, source] of [["privacy", privacy], ["data-deletion", dataDeletion]]) {
    for (const [fact, forms] of Object.entries(FACTS)) {
      assert.ok(source.includes(forms.en), `${name} (English) is missing the fact "${fact}": ${forms.why}`);
      assert.ok(source.includes(forms.te), `${name} (Telugu) is missing the fact "${fact}": ${forms.why}`);
    }
  }
});

test("the account page's erasure copy says what is kept, why, and that the person is gone", () => {
  // The member about to delete reads this page, not /privacy. It must not say
  // "records are not erased" next to a privacy page that says the opposite: the
  // kept records are named with their reason, and the person is stated as gone.
  const facts = [
    { en: "Payment records, because the law requires them", te: "చట్టం కోసం ఉంచే payment రికార్డులు" },
    { en: "One audit line, because a deletion has to be showable", te: "తొలగింపు జరిగిందని చూపించడానికి ఒక audit లైన్" },
    { en: "so the other member's record stays true", te: "ఎదుటి సభ్యుడి రికార్డ్ నిజంగా ఉండాలి" },
    { en: "None of it identifies you", te: "ఇవి ఏవీ మిమ్మల్ని గుర్తించవు" },
    { en: "everything you gave us is gone", te: "మీరు ఇచ్చినదంతా పోతుంది" },
  ];
  for (const fact of facts) {
    assert.ok(accountPage.includes(fact.en), `the account page (English) is missing: ${fact.en}`);
    assert.ok(accountPage.includes(fact.te), `the account page (Telugu) is missing: ${fact.te}`);
  }
  // Erasure is self-service on this page now; a member must not be sent to a
  // privacy contact for it.
  assert.ok(!/For an erasure request, see/.test(accountPage),
    "the hide copy still sends the member to a privacy contact for erasure");
  // What stays is a list with a reason beside each item, not a running
  // paragraph: this is the one decision a member has to scan before acting.
  const block = accountPage.slice(accountPage.indexOf("Want your account and data erased"));
  const listStart = block.indexOf("<ul");
  const listEnd = block.indexOf("</ul>");
  assert.ok(listStart !== -1 && listEnd > listStart,
    "the erasure block has no list, so what stays cannot be scanned");
  const list = block.slice(listStart, listEnd);
  assert.ok(/payment/.test(list) && /audit/.test(list) && /interest requests/.test(list),
    "the stays list does not carry all three items with their reasons");
  // Register: the Telugu paragraph must not open with an English clause. An
  // English noun with a Telugu suffix is normal here; an English verb phrase is
  // not, and this is the most serious sentence on the page.
  assert.ok(!accountPage.includes('"Delete my account మీ'),
    "the Telugu erasure paragraph opens with an English clause");
  // The most destructive control on the site must not be the one button that
  // switches language on the Telugu page.
  assert.ok(accountPage.includes("నా ఖాతాను తొలగించండి"),
    "the Telugu page's erasure control is still labelled in English");
});

test("the account page really offers the delete control the copy points at", () => {
  assert.ok(
    /intent:\s*"delete"/.test(accountPage),
    "the copy tells members to use Delete my account, but the account page posts no delete intent",
  );
  assert.ok(
    /\/api\/user\/erasure-preview/.test(accountPage),
    "the account page does not fetch the erasure preview, so the member is not shown what is erased before confirming",
  );
  assert.ok(
    /erasure-due|erasure\?\.due_at|due_at/.test(accountPage),
    "the account page never shows the date the erasure runs",
  );
  // The stack's half of this test: the same control has to clear a staff hold through
  // the shared helper, or "show it again" would not restore the prior listing.
  assert.ok(
    /_clear_hidden_state\(user\)/.test(restore),
    "restore_profile_visibility no longer clears the hidden state, so the copy's \"show it again\" would not restore the prior listing.",
  );
  assert.ok(
    /hidden_from_status/.test(safetySource),
    "the shared release helper no longer reads the recorded prior status, so \"show it again\" would not restore the prior listing.",
  );
});

test("the self-service erase the copy offers is implemented", () => {
  assert.ok(
    api.includes('@app.get("/api/user/erasure-preview")'),
    "the copy offers a self-service erase, but the preview endpoint is gone",
  );
  assert.ok(
    api.includes("def _erasure_cycle("),
    "the copy offers a self-service erase, but nothing runs it on the stated date",
  );
  assert.match(api, /ERASURE\.start_hourly\(/, "the erasure sweep is never scheduled");
});

test("no surface still says credits are forfeited on deletion", () => {
  const surfaces = { privacy, dataDeletion, supportKb, terms: read("../src/app/(telugu)/terms/page-client.tsx"),
                     refund: read("../src/app/(telugu)/refund/page-client.tsx") };
  for (const [name, source] of Object.entries(surfaces)) {
    assert.ok(!/credits?\s+(?:are\s+)?forfeit/i.test(source), `${name} still says credits are forfeited`);
    assert.ok(!/credits forfeit/i.test(source), `${name} still says credits forfeit`);
    assert.ok(!/క్రెడిట్లు రద్దు/.test(source), `${name} still says credits are cancelled`);
  }
  // And the code really does not zero them, which is what the copy now says.
  assert.ok(
    !sweep.includes('credits"] = 0') && !sweep.includes("credits'] = 0"),
    "the erasure sweep now zeroes credits; the copy says the balance is not paid out and not zeroed",
  );
  assert.ok(
    /not pay(?:s|ed)? (?:them )?out/i.test(privacy + dataDeletion) || /డబ్బుగా ఇవ్వదు/.test(privacy + dataDeletion),
    "neither page says what happens to credits",
  );
});

test("no page says erasure can be undone", () => {
  for (const [name, source] of [["privacy", privacy], ["data-deletion", dataDeletion]]) {
    assert.ok(
      !/(?<!cannot )be undone/.test(source),
      `${name} tells a member that erasure can be undone; it cannot`,
    );
    assert.ok(
      !/తొలగించిన తర్వాత వెనక్కి తీసుకోవచ్చు/.test(source),
      `${name} tells a member that erasure can be undone; it cannot`,
    );
  }
});

test("the copy does not promise a fixed completion date for an emailed request", () => {
  for (const [name, source] of [["privacy", privacy], ["data-deletion", dataDeletion]]) {
    assert.ok(
      !/erasure (?:is|will be) (?:completed|done) (?:on|by) /i.test(source),
      `${name} promises a completion date the support route does not give`,
    );
  }
});

test("the notice only offers self-service once the server has confirmed it", () => {
  // The capability arrives from /api/auth/capabilities and is null until it does.
  // A copy branch keyed on `=== false` renders the self-service promise while the
  // answer is still unknown, so a deployment with the feature off would tell a
  // member about a door the route refuses. Only an answer of exactly true may
  // switch the copy, which is what the hook's own docstring says.
  assert.ok(
    !/erasureSelfService === false/.test(privacy),
    "the privacy notice claims self-service erasure before the capability is confirmed",
  );
  assert.ok(
    /erasureSelfService !== true/.test(privacy),
    "the privacy notice no longer gates the self-service copy on a confirmed answer",
  );
  // This used to require the literal sentence "self-service erase is switched off".
  // That sentence was true when the feature was off and false for every member who
  // had it, because the unknown state renders the off-variant too. The assertion now
  // holds the rule the literal stood for: the off-variant must not promise the
  // self-service route, and it must name the way to request erasure instead.
  const offVariant = (privacy.match(/erasureSelfService !== true \? "((?:[^"\\]|\\.)*)"/) || [])[1] || "";
  assert.ok(offVariant.length > 0, "the off-variant is not a string this test can read");
  assert.ok(
    !/Delete my account/.test(offVariant),
    "the off-variant promises the self-service route before the capability is confirmed",
  );
  assert.ok(
    /erasure request/.test(offVariant),
    "the off-variant does not tell the reader how to request erasure",
  );
});

test("the refund page names the account controls in the member's own language", () => {
  // A Telugu page that tells a reader to press "Delete my account" is telling them
  // to look for a label their page does not show: the Telugu control reads
  // నా ఖాతాను తొలగించండి. The money-copy gate caught this; the assertion is here so
  // the reason survives the gate.
  assert.ok(
    refund.includes("ప్రొఫైల్ దాచు") && refund.includes("నా ఖాతాను తొలగించండి"),
    "the Telugu refund copy does not name the Telugu account controls",
  );
});
