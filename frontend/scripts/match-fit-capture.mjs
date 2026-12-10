/**
 * Matching v1 captures: the confirm panel and the Best fit list at phone and
 * laptop widths, from the real built page. Every /api call is answered from the
 * fixture the real engine produced (qa/matching-v1/fixture.py), so the counts
 * and the order on screen are the engine's own numbers.
 *
 *   node scripts/match-fit-capture.mjs http://127.0.0.1:3100 /tmp/mv-fixture /downloads/matching-v1
 */
import fs from "node:fs";
import path from "node:path";
import { chromium } from "@playwright/test";

const [base, fixtureDir, outDir] = process.argv.slice(2);
const read = (name) => JSON.parse(fs.readFileSync(path.join(fixtureDir, name), "utf8"));
const prefs = read("prefs.json");
const profile = read("profile.json");
const newest = read("newest.json");
const bestFit = read("best_fit.json");
const included = read("include.json");

fs.mkdirSync(outDir, { recursive: true });
const browser = await chromium.launch();
// Element shots of a tall panel stitch the viewport, so fixed chrome (header,
// bottom bar, skip link) lands in the middle of the image and covers rows.
const hideChrome = (page) => page.addStyleTag({ content: "header, footer, nav, .fixed, .sticky { visibility: hidden !important; }" });
const results = [];

for (const width of [390, 1440]) {
  const page = await browser.newPage({ viewport: { width, height: width === 390 ? 900 : 1000 } });
  await page.route("**/api/**", async (route) => {
    const url = new URL(route.request().url());
    const method = route.request().method();
    if (url.pathname === "/api/profile/preferences" && method === "GET") return route.fulfill({ json: prefs });
    if (url.pathname === "/api/profile/preferences") return route.fulfill({ json: { success: true } });
    if (url.pathname === "/api/profile/SYN-ME") return route.fulfill({ json: profile });
    if (url.pathname === "/api/matches/partner-preferred") {
      const sort = url.searchParams.get("sort");
      if (sort !== "best_fit") return route.fulfill({ json: newest });
      return route.fulfill({ json: url.searchParams.get("include_hidden") === "1" ? included : bestFit });
    }
    return route.fulfill({ json: { success: true, authenticated: true, tsap_id: "SYN-ME", items: [], profiles: [], matches: [], total: 0, notifications: [], unread: 0 } });
  });
  await page.addInitScript(() => {
    localStorage.setItem("tsap_id", "SYN-ME");
    localStorage.setItem("tsap_token", "synthetic-only");
    localStorage.setItem("tsap_lang", "en");
  });
  await page.goto(`${base}/en/matches`, { waitUntil: "domcontentloaded" });
  // Locate the panel by its own sort control, not by the member-facing aria-label:
  // the Telugu copy pass owns that label and rewrites it (#343), and a capture that
  // breaks on a wording change proves nothing about the matching.
  const panel = page.locator("section").filter({ has: page.getByRole("button", { name: "Most matched first" }) });
  await panel.waitFor({ state: "visible", timeout: 60000 });
  // Newest first as the page loads it: recorded so the two orders can be
  // compared as orders, not as labels.
  const orderNewest = await panel.locator("li > a p:first-child").allInnerTexts();
  await page.screenshot({ path: path.join(outDir, `page-${width}-newest.png`), animations: "disabled" });
  // The list itself, both orders: the page shot only shows the top of the page,
  // so the order has to be photographed where the order is.
  await hideChrome(page);
  await panel.locator("ul.mt-3.space-y-2").screenshot({ path: path.join(outDir, `list-${width}-newest.png`), animations: "disabled" });
  await page.getByRole("button", { name: "Most matched first" }).click();
  await page.waitForSelector("text=/\\d+ of your \\d+ choices match|All \\d+ of your choices match/", { timeout: 30000 });
  await page.waitForTimeout(300);
  const orderBest = await panel.locator("li > a p:first-child").allInnerTexts();
  await panel.locator("ul.mt-3.space-y-2").screenshot({ path: path.join(outDir, `list-${width}-bestfit.png`), animations: "disabled" });
  await page.screenshot({ path: path.join(outDir, `page-${width}-bestfit-collapsed.png`), animations: "disabled" });
  await panel.getByRole("button", { name: /Show choices/ }).click();
  await page.waitForTimeout(200);
  await page.screenshot({ path: path.join(outDir, `page-${width}-bestfit-expanded.png`), animations: "disabled" });
  await hideChrome(page);
  await panel.screenshot({ path: path.join(outDir, `panel-${width}-expanded.png`), animations: "disabled" });
  const hiddenLine = await panel.locator("p.font-bold.text-slate-800").first().innerText().catch(() => "");
  let unlistedNote = "";
  if (await panel.getByRole("button", { name: "Include these" }).count()) {
    await panel.getByRole("button", { name: "Include these" }).click();
    await page.waitForSelector("text=/Left blank:/", { timeout: 30000 });
    await page.waitForTimeout(300);
    unlistedNote = (await panel.locator("li p.text-slate-600").last().innerText().catch(() => "")).trim();
    await panel.locator("li").last().scrollIntoViewIfNeeded();
    await page.waitForTimeout(200);
    // Panel only: the page below the fit section is answered by a harness stub,
    // so a full-page shot would show "Could not load profiles" and prove nothing.
    await panel.screenshot({ path: path.join(outDir, `panel-${width}-include.png`), animations: "disabled" });
  }
  const counts = await panel.locator("li p.text-maroon").allInnerTexts();
  results.push({ width, orderNewest, orderBest, hiddenLine, unlistedNote, counts });
  await page.close();
}

// Below-threshold pass: a member who confirmed two choices. The engine shows no
// count, so this proves the panel does not invent one at a lower threshold.
{
  const page = await browser.newPage({ viewport: { width: 390, height: 900 } });
  const lowConfirmed = read("low_confirmed.json");
  const prefsLow = read("prefs_low.json");
  await page.route("**/api/**", async (route) => {
    const url = new URL(route.request().url());
    if (url.pathname === "/api/profile/preferences" && route.request().method() === "GET") return route.fulfill({ json: prefsLow });
    if (url.pathname === "/api/profile/preferences") return route.fulfill({ json: { success: true } });
    if (url.pathname === "/api/profile/SYN-ME") return route.fulfill({ json: profile });
    if (url.pathname === "/api/matches/partner-preferred") return route.fulfill({ json: lowConfirmed });
    return route.fulfill({ json: { success: true, authenticated: true, tsap_id: "SYN-ME", items: [], profiles: [], matches: [], total: 0 } });
  });
  await page.addInitScript(() => {
    localStorage.setItem("tsap_id", "SYN-ME");
    localStorage.setItem("tsap_token", "synthetic-only");
    localStorage.setItem("tsap_lang", "en");
  });
  await page.goto(`${base}/en/matches`, { waitUntil: "domcontentloaded" });
  // Locate the panel by its own sort control, not by the member-facing aria-label:
  // the Telugu copy pass owns that label and rewrites it (#343), and a capture that
  // breaks on a wording change proves nothing about the matching.
  const panel = page.locator("section").filter({ has: page.getByRole("button", { name: "Most matched first" }) });
  await panel.waitFor({ state: "visible", timeout: 60000 });
  await page.getByRole("button", { name: "Most matched first" }).click();
  await page.waitForTimeout(600);
  const countLines = await panel.locator("li p.text-maroon").allInnerTexts();
  const needThree = await panel.getByText("Confirm at least 3 choices to see the count").count();
  await hideChrome(page);
  await panel.screenshot({ path: path.join(outDir, "panel-390-two-confirmed.png"), animations: "disabled" });
  results.push({ width: 390, lang: "en", twoConfirmed: { countLines, needThree } });
  await page.close();
}

// Telugu pass at phone width: the labels are longer, so this is where a
// mid-word break would show up first.
{
  const page = await browser.newPage({ viewport: { width: 390, height: 900 } });
  await page.route("**/api/**", async (route) => {
    const url = new URL(route.request().url());
    if (url.pathname === "/api/profile/preferences" && route.request().method() === "GET") return route.fulfill({ json: prefs });
    if (url.pathname === "/api/profile/preferences") return route.fulfill({ json: { success: true } });
    if (url.pathname === "/api/profile/SYN-ME") return route.fulfill({ json: profile });
    if (url.pathname === "/api/matches/partner-preferred") {
      return route.fulfill({ json: url.searchParams.get("sort") === "best_fit" ? bestFit : newest });
    }
    return route.fulfill({ json: { success: true, authenticated: true, tsap_id: "SYN-ME", items: [], profiles: [], matches: [], total: 0 } });
  });
  await page.addInitScript(() => {
    localStorage.setItem("tsap_id", "SYN-ME");
    localStorage.setItem("tsap_token", "synthetic-only");
    localStorage.setItem("tsap_lang", "te");
  });
  await page.goto(`${base}/matches`, { waitUntil: "domcontentloaded" });
  const panel = page.locator("section").filter({ has: page.getByRole("button", { name: /ఎక్కువ సరిపోయే/ }) });
  await panel.waitFor({ state: "visible", timeout: 60000 });
  await page.getByRole("button", { name: /ఎక్కువ సరిపోయే/ }).click();
  await page.waitForSelector("text=/మీ \\d+ ఎంపికల్లో \\d+ కలిశాయి|మీ \\d+ ఎంపికలు అన్నీ కలిశాయి/", { timeout: 30000 });
  await page.waitForTimeout(300);
  const orderBestTe = await panel.locator("li > a p:first-child").allInnerTexts();
  await panel.getByRole("button", { name: /ఎంపికలు చూపించు/ }).click();
  await page.waitForTimeout(300);
  await hideChrome(page);
  await panel.screenshot({ path: path.join(outDir, "panel-390-expanded-te.png"), animations: "disabled" });
  const countsTe = await panel.locator("li p.text-maroon").allInnerTexts();
  results.push({ width: 390, lang: "te", orderBest: orderBestTe, counts: countsTe });
  await page.close();
}
await browser.close();
fs.writeFileSync(path.join(outDir, "capture.json"), JSON.stringify(results, null, 2));
console.log(JSON.stringify(results, null, 2));
