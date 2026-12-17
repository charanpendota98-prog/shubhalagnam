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
  assert.match(restore, /user\["status"\] = prior_status if prior_status in \{"active", "approved"\}/);
  for (const [name, source] of [["privacy", privacy], ["data-deletion", dataDeletion]]) {
    assert.ok(!source.includes("శాశ్వతం"), `${name} claims the deletion is permanent`);
    assert.ok(!/permanent(?:ly)?\b/i.test(source), `${name} claims the deletion is permanent`);
  }
});

test("the endpoint does not claim full erasure", () => {
  assert.ok(!/erase all (?:profile|stored)/i.test(del.replace(/does not erase all[^"]*/g, "")));
  assert.match(del, /does not erase all profile, payment, audit, or archive records/);
});

// One sentence, both pages, both locales. If you reword it, reword it in both
// places: a member who reads /privacy and then /data-deletion must not be told
// two different things about the same button.
const TE =
  "Delete చేస్తే మీ ప్రొఫైల్ సైట్ నుంచి, search నుంచి వెంటనే తొలగిపోతుంది, మీ సెషన్లు ముగుస్తాయి, ఇచ్చిపుచ్చుకున్న సంప్రదింపులు మూసుకుపోతాయి. ప్రొఫైల్, చెల్లింపు, ఆడిట్ రికార్డులు, ఫోటోలు, వాయిస్ పరిచయం ఉంచబడతాయి; వాటిని పూర్తిగా తొలగించాలంటే గోప్యతా సంప్రదింపు చిరునామాకు erasure request పంపండి. మీరు మళ్లీ ప్రొఫైల్ చూపించుకోవచ్చు, కానీ మూసుకుపోయిన సంప్రదింపులు తిరిగి రావు.";
const EN =
  "Deleting takes your profile off the site and out of search immediately, ends your sessions, and closes contacts you had accepted. Your profile, payment and audit records, your photos and any voice intro are kept; to have those erased, send an erasure request to the privacy contact. You can show your profile again later, but contacts that were closed do not come back.";

test("both pages carry the same delete sentence in both locales", () => {
  for (const [name, source] of [["privacy", privacy], ["data-deletion", dataDeletion]]) {
    assert.ok(source.includes(TE), `${name} is missing the Telugu delete sentence`);
    assert.ok(source.includes(EN), `${name} is missing the English delete sentence`);
  }
});

test("the copy names the media it keeps and the undo it offers", () => {
  for (const source of [privacy, dataDeletion]) {
    assert.ok(source.includes("ఫోటోలు, వాయిస్ పరిచయం ఉంచబడతాయి"));
    assert.ok(source.includes("your photos and any voice intro are kept"));
    assert.ok(source.includes("మళ్లీ ప్రొఫైల్ చూపించుకోవచ్చు"));
    assert.ok(source.includes("show your profile again later"));
  }
});

test("delete is never described as a hide alone", () => {
  for (const [name, source] of [["privacy", privacy], ["data-deletion", dataDeletion]]) {
    assert.ok(
      !/public search నుంచి hide చేస్తుంది/.test(source),
      `${name} describes delete as hiding the profile; that is the other button`,
    );
    assert.ok(
      !/hides the profile from public search/.test(source),
      `${name} describes delete as hiding the profile; that is the other button`,
    );
  }
});
