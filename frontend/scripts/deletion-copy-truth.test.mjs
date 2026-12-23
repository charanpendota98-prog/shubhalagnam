// The delete page copy and the delete endpoint must describe the same act.
// If the endpoint starts erasing media (or stops keeping the prior state, so a
// deleted profile can no longer be shown again), this fails and names the
// sentence that has to change with it. Same in the other direction: the copy
// may not claim permanence or erasure the endpoint does not do.
import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";

const api = fs.readFileSync(new URL("../../backend/main.py", import.meta.url), "utf8");
const read = (p) => fs.readFileSync(new URL(p, import.meta.url), "utf8");
const privacy = read("../src/app/(telugu)/privacy/page-client.tsx");
const dataDeletion = read("../src/app/(telugu)/data-deletion/page-client.tsx");

function endpoint(name) {
  const start = api.indexOf(`def ${name}(`);
  assert.ok(start > 0, `${name} not found in backend/main.py`);
  const next = api.indexOf("\n@app.", start);
  assert.ok(next > start, `could not find the end of ${name}`);
  return api.slice(start, next);
}

const del = endpoint("delete_user_account");

// Every way this codebase erases a stored file.
const ERASURE = [
  /os\.remove\(/,
  /\.unlink\(/,
  /shutil\.rmtree/,
  /delete_media/,
  /erase_media/,
  /purge_media/,
  /remove_media/,
];

test("the delete endpoint keeps media, so the copy may say it is kept", () => {
  for (const pattern of ERASURE) {
    assert.ok(
      !pattern.test(del),
      `delete_user_account now erases stored files (${pattern}). The delete copy on /privacy and /data-deletion says photos and the voice intro are kept; change one side or the other before shipping.`,
    );
  }
  assert.match(del, /preserved like other account records/);
});

test("a deleted profile can be shown again, so the copy may not say permanent", () => {
  assert.match(del, /user\["hidden_from_status"\] = user\.get\("status"\)/);
  const restore = endpoint("restore_profile_visibility");
  assert.match(restore, /status not in \{"deleted", "married_fixed", "hidden"\}/);
  // The landing state is written in one place now, because the member's own restore and a
  // staff release of a hold must land in the same spot. The pin follows the call.
  assert.match(restore, /_clear_hidden_state\(user\)/);
  const clear = endpoint("_clear_hidden_state");
  assert.match(clear, /user\["status"\] = prior_status if prior_status in \{"active", "approved"\}/);
  for (const [name, source] of [["privacy", privacy], ["data-deletion", dataDeletion]]) {
    assert.ok(!source.includes("శాశ్వతం"), `${name} claims the deletion is permanent`);
    assert.ok(!/permanent(?:ly)?\b/i.test(source), `${name} claims the deletion is permanent`);
  }
});

test("the endpoint does not claim full erasure", () => {
  assert.ok(!/erase all (?:profile|stored)/i.test(del.replace(/does not erase all[^"]*/g, "")));
  assert.match(del, /does not erase all profile, payment, audit, or archive records/);
});

// The copy pins FACTS, not sentences. An earlier version of this file pinned the
// exact wording of the delete sentence, which meant the guard enforced whatever the
// sentence said - including a sentence that told members a delete ends their sessions
// when the account page's only control sends no intent and therefore hides. A guard
// that pins prose locks in a lie as easily as a truth. These pin the four facts the
// member is told, and each one is checkable against the endpoint below.
const FACTS = {
  reversibleClose: {
    en: "sign in again",
    te: "sign in చేసి",
    why: "close is reversible by the member",
  },
  eraseIsRequest: {
    en: "erasure request",
    te: "erasure request",
    why: "erasure goes through a request, not a control",
  },
  eraseIsFinal: {
    en: "cannot be undone",
    te: "వెనక్కి తీసుకోలేరు",
    why: "erasure is not reversible",
  },
  filesAreKept: {
    en: "photo files",
    te: "ఫోటో ఫైళ్లు",
    why: "stored files are kept by close",
  },
};

test("both pages state the same four facts in both locales", () => {
  for (const [name, source] of [["privacy", privacy], ["data-deletion", dataDeletion]]) {
    for (const [fact, forms] of Object.entries(FACTS)) {
      assert.ok(source.includes(forms.en), `${name} (English) is missing the fact "${fact}": ${forms.why}`);
      assert.ok(source.includes(forms.te), `${name} (Telugu) is missing the fact "${fact}": ${forms.why}`);
    }
  }
});

test("no page claims the account page's control ends the session", () => {
  for (const [name, source] of [["privacy", privacy], ["data-deletion", dataDeletion]]) {
    assert.ok(!/ends your sessions/.test(source), `${name} says a member action ends their sessions`);
    assert.ok(!/మీ సెషన్లు ముగుస్తాయి/.test(source), `${name} says a member action ends their sessions`);
  }
});

test("no page points at a delete control the account page does not offer", () => {
  for (const [name, source] of [["privacy", privacy], ["data-deletion", dataDeletion]]) {
    assert.ok(
      !/delete option on the account page/i.test(source),
      `${name} points at a delete option; the account page's control sends no intent and hides`,
    );
    assert.ok(!/delete ఎంపిక/.test(source), `${name} points at a delete option on the account page`);
  }
});

test("the copy's restore claim is backed by the restore endpoint", () => {
  const restore = endpoint("restore_profile_visibility");
  assert.ok(
    /"deleted"/.test(restore),
    'the copy tells a member they can show their profile again, but restore_profile_visibility no longer accepts status "deleted". Change the copy or the endpoint.',
  );
  assert.ok(
    /_clear_hidden_state\(user\)/.test(restore),
    "restore_profile_visibility no longer clears the hidden state, so the copy's \"show it again\" would not restore the prior listing.",
  );
  assert.ok(
    /hidden_from_status/.test(endpoint("_clear_hidden_state")),
    "the shared release helper no longer reads the recorded prior status, so \"show it again\" would not restore the prior listing.",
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

test("the copy's erase claim is backed by there being no self-service erase", () => {
  for (const source of [privacy, dataDeletion]) {
    assert.ok(
      !/self-service erase is available|erase your data yourself/i.test(source),
      "the copy offers a self-service erase the repository does not implement",
    );
  }
});
