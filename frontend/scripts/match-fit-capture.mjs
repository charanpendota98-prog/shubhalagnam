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

fs.mkdirSync(outDir, { recursive: true });
const browser = await chromium.launch();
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
      return route.fulfill({ json: url.searchParams.get("sort") === "best_fit" ? bestFit : newest });
    }
    return route.fulfill({ json: { success: true, authenticated: true, tsap_id: "SYN-ME", items: [], profiles: [], matches: [], total: 0, notifications: [], unread: 0 } });
  });
  await page.addInitScript(() => {
    localStorage.setItem("tsap_id", "SYN-ME");
    localStorage.setItem("tsap_token", "synthetic-only");
    localStorage.setItem("tsap_lang", "en");
  });
  await page.goto(`${base}/en/matches`, { waitUntil: "domcontentloaded" });
  const panel = page.locator('section[aria-label="Your preferences list"]');
  await panel.waitFor({ state: "visible", timeout: 60000 });
  await page.getByRole("button", { name: "Most matched first" }).click();
  await page.waitForSelector("text=/\\d+ matched of \\d+ checked/", { timeout: 30000 });
  await page.waitForTimeout(300);
  const orderBest = await panel.locator("li > a p:first-child").allInnerTexts();
  await panel.screenshot({ path: path.join(outDir, `panel-${width}-bestfit.png`), animations: "disabled" });
  await page.screenshot({ path: path.join(outDir, `page-${width}-bestfit.png`), animations: "disabled" });
  await page.getByRole("button", { name: "Newest first" }).click();
  await page.waitForTimeout(500);
  const orderNewest = await panel.locator("li > a p:first-child").allInnerTexts();
  await page.screenshot({ path: path.join(outDir, `page-${width}-newest.png`), animations: "disabled" });
  const counts = await panel.locator("li p.font-bold.text-maroon").allInnerTexts();
  results.push({ width, orderBest, orderNewest, counts });
  await page.close();
}
await browser.close();
fs.writeFileSync(path.join(outDir, "capture.json"), JSON.stringify(results, null, 2));
console.log(JSON.stringify(results, null, 2));
