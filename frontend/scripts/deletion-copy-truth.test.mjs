// The deletion copy and the deletion endpoints must describe the same acts.
//
// Two member-facing actions exist now, and this guard keeps each sentence tied to
// the code behind it:
//   HIDE PROFILE closes the listing and keeps the record — the member can sign in
//   again and show it again.
//   DELETE MY ACCOUNT erases the person after a stated 30-day window — the sweep in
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
const read = (p) => fs.readFileSync(new URL(p, import.meta.url), "utf8");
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
  graceIsStated: {
    en: "30 days",
    te: "30 రోజుల",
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
