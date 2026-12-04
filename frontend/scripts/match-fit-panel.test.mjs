import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { fitPanelEnabled } from "../src/lib/match-fit-copy.mjs";

const panel = fs.readFileSync("src/components/FitMatchesPanel.tsx", "utf8");
const page = fs.readFileSync("src/app/(telugu)/matches/page-client.tsx", "utf8");

test("flag is exact-string opt-in", () => {
  for (const v of [undefined, "", "0", "true", "yes", " 1", "1 ", 1]) assert.equal(fitPanelEnabled(v), false, String(v));
  assert.equal(fitPanelEnabled("1"), true);
});

test("matches page mounts the panel only behind the flag", () => {
  assert.ok(page.includes("fitPanelEnabled(process.env.NEXT_PUBLIC_MATCH_FIT_UI_ENABLED) ? ("));
  assert.equal((page.match(/<FitMatchesPanel/g) || []).length, 1);
});

test("panel keeps Newest default, uses helpers, never builds sort itself", () => {
  assert.ok(panel.includes('useState<"newest" | "best_fit">("newest")'));
  assert.ok(panel.includes("sortParam(pick)"));
  assert.ok(panel.includes("fitCardLine(") && panel.includes("fitWhySheet(") && panel.includes("hiddenCounterLine("));
  assert.ok(!/best_fit["']?\s*\)?\s*&sort/.test(panel));
});

test("percentage only comes from the why sheet, never the card line", () => {
  assert.ok(!/\.percent\b/.test(panel));
});

test("panel has no banned claims and no dangerouslySetInnerHTML", () => {
  assert.ok(!/perfect|best match|guarantee|dangerouslySetInnerHTML/i.test(panel));
  assert.ok(!/compatib/i.test(panel));
});

test("owner-only: only the member's own saved id is requested", () => {
  assert.ok(panel.includes('localStorage.getItem("tsap_id")'));
  assert.ok(panel.includes("encodeURIComponent(id)"));
});
