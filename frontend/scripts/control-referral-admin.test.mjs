import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

const root = path.resolve(new URL("..", import.meta.url).pathname);
const console_ = fs.readFileSync(path.join(root, "src/components/control/ReferralAdminConsole.tsx"), "utf8");
const dashboard = fs.readFileSync(path.join(root, "src/components/control/Dashboard.tsx"), "utf8");

test("every referral admin POST carries the control CSRF header", () => {
  assert.match(console_, /"X-Control-CSRF": me\.csrf/);
  // All writes go through the single post() helper - no bare fetch POST.
  const posts = console_.match(/method: "POST"/g) || [];
  assert.equal(posts.length, 1, "POSTs must be centralized in post()");
});

test("write controls are role-gated exactly like the backend", () => {
  assert.match(console_, /const owner = me\.role === "owner"/);
  assert.match(console_, /const financeAccess = owner \|\| me\.role === "finance"/);
  assert.match(console_, /const canWrite = \["owner", "worker", "moderator", "support"\]\.includes\(me\.role\)/);
  // kill switch + config are owner-only; adjust is finance-only.
  assert.match(console_, /\{owner && \(\s*<button[^]*?kill-switch/);
  assert.match(console_, /\{financeAccess && \(/);
});

test("device_hash ban values are masked, never rendered raw", () => {
  assert.match(console_, /b\.kind === "device_hash" \? `\$\{b\.value\.slice\(0, 6\)\}…` : b\.value/);
});

test("money stays integer paise at the boundary", () => {
  assert.match(console_, /Math\.round\(rupees \* 100\)/);
  assert.match(console_, /\(paise \/ 100\)\.toLocaleString/);
});

test("adjust posts one idempotency id per intent, not per click", () => {
  assert.match(console_, /const adjustId = useRef\(""\)/);
  assert.doesNotMatch(console_, /adjust_id: crypto\.randomUUID\(\)/);
  assert.match(console_, /adjust_id: adjustId\.current/);
});

test("flag clear requires a reason and is keyed member:flag", () => {
  assert.match(console_, /const fkey = `\$\{f\.member\}:\$\{fl\.flag\}`/);
  assert.match(console_, /!\(flagReasons\[fkey\] \|\| ""\)\.trim\(\)/);
});

test("expired sessions route to the locale-aware control login", () => {
  assert.match(console_, /import \{ useLocaleRouter \} from "@\/lib\/locale-navigation"/);
  assert.doesNotMatch(console_, /import \{ useRouter \} from "next\/navigation"/);
  assert.match(console_, /if \(r\.status === 401\) \{\s*\/\/[^\n]*\n\s*router\.push\("\/control\/login"\)/);
});

test("holdback renders from holdback_paise, never a phantom key", () => {
  assert.match(console_, /f\.balance\.holdback_paise \?\? 0/);
  assert.doesNotMatch(console_, /held_paise/);
});

test("wallet adjustment is confirmed before the money write", () => {
  const confirmAt = console_.indexOf("window.confirm(");
  const postAt = console_.indexOf('post("/api/control/referral/adjust"');
  assert.ok(confirmAt > -1, "adjust must ask first");
  assert.ok(postAt > confirmAt, "the confirm must gate the POST");
});

test("the console tab is only in the owner and finance tab lists", () => {
  const ownerBlock = dashboard.match(/const ownerTabs = \[[^]*?\];/);
  const financeBlock = dashboard.match(/const financeTabs = \[[^]*?\];/);
  const workerBlock = dashboard.match(/const safeWorkerTabs = \[[^]*?\];/);
  assert.match(ownerBlock[0], /referralAdmin/);
  assert.match(financeBlock[0], /referralAdmin/);
  assert.ok(!workerBlock || !workerBlock[0].includes("referralAdmin"));
});
