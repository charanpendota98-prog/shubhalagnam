import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

const root = path.resolve(new URL("..", import.meta.url).pathname);
const bot = fs.readFileSync(path.join(root, "src/components/SupportBot.tsx"), "utf8");
const admin = fs.readFileSync(path.join(root, "src/components/control/SupportBotAdmin.tsx"), "utf8");

test("widget never renders HTML and never shows the original of a flagged secret", () => {
  assert.doesNotMatch(bot, /dangerouslySetInnerHTML/);
  assert.match(bot, /const shown = j\.type === "pii_warning" \? String\(j\.masked/);
  assert.match(bot, /\{ role: "user", text: shown \}/);
  // An unreadable or untyped success body fails closed and restores the input.
  assert.match(bot, /typeof typed\.type !== "string" \|\| typeof typed\.message_id !== "string"/);
  assert.match(bot, /body that cannot be read is a failure[^]*?return \{ ok: false/);
  // The user turn is added only after the server answered, using the masked text.
  assert.doesNotMatch(bot, /setMsgs\(\(m\) => \[\.\.\.m, \{ role: "user", text: q \}\]\)/);
});

test("network failures cannot leave the widget stuck", () => {
  assert.match(bot, /\} catch \{\s*return \{ ok: false, status: 0/);
});

test("delete reports the real result and is blocked while busy", () => {
  assert.match(bot, /if \(!r\.ok\) \{[^}]*Could not delete the chat/);
  assert.match(bot, /onClick=\{\(\) => void forget\(\)\} disabled=\{busy\}/);
});

test("delete says the request she raised is still open, in both languages", () => {
  // A member who tidies up her chat must not silently cancel a request she deliberately raised.
  assert.match(bot, /requests_kept/);
  assert.match(bot, /Your request to the team is still open and they can still see it/);
  assert.match(bot, /మీరు టీమ్‌కి పంపిన రిక్వెస్ట్ ఇంకా ఓపెన్‌గా ఉంది/);
  // and the plain sentence still exists for a member with no request on the queue
  assert.match(bot, /"This chat was deleted"/);
});

test("stale cards show the backend stale note", () => {
  assert.match(bot, /stale_note/);
  assert.match(bot, /m\.stale &&/);
});

test("focus moves into the dialog and returns to the launcher", () => {
  assert.match(bot, /inputRef\.current\?\.focus\(\)/);
  assert.match(bot, /launcherRef\.current\?\.focus\(\)/);
});

test("touch targets are at least 44px (min-h-11), none smaller", () => {
  assert.doesNotMatch(bot, /min-h-(6|8|10)\b/);
  assert.doesNotMatch(admin, /min-h-(6|8|10)\b/);
});

test("feedback says thanks only when the backend reports success", () => {
  assert.match(bot, /r\.ok && r\.json\.success === true/);
});

test("dashboard tab strip is at least 44px tall", () => {
  const dash = fs.readFileSync(path.join(root, "src/components/control/Dashboard.tsx"), "utf8");
  assert.match(dash, /className=\{`min-h-11 shrink-0 rounded-2xl px-4 py-2 text-xs font-black/);
});

test("admin writes carry CSRF and each status select names its ticket", () => {
  assert.match(admin, /"X-Control-CSRF"/);
  assert.match(admin, /\{tr\("Status", "Status"\)\} \{t\.id\}/);
  assert.match(admin, /role="alert"/);
});
