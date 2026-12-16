import { chromium } from "playwright";
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1180, height: 1000 }, deviceScaleFactor: 2 });
await page.addInitScript(() => localStorage.setItem("tsap_lang", "te"));
await page.route("**/api/**", (r) => {
  const u = r.request().url();
  if (u.includes("verify")) return r.fulfill({ json: { valid: true, tsap_id: "MV1001" } });
  if (u.includes("/api/saved")) return r.fulfill({ json: { saved: [] } });
  if (u.includes("/api/search")) return r.fulfill({ status: 502, json: { detail: "bad gateway" } });
  return r.fulfill({ json: { success: true, saved: false, items: [], searches: [] } });
});
await page.goto("http://127.0.0.1:3116/matches?caste=Reddy&age_min=30&age_max=40", { waitUntil: "networkidle" });
await page.waitForTimeout(2500);
const out = await page.evaluate(() => {
  const alerts = [...document.querySelectorAll('[role="alert"]')].map((a) => a.innerText.replace(/\n+/g, " | "));
  return {
    allAlerts: alerts,
    heading: document.querySelector("h2")?.innerText.trim(),
    casteChip: document.body.innerText.includes("రెడ్డి"),
    ageChip: document.body.innerText.includes("30 - 40"),
    url: location.href,
    retryButtons: [...document.querySelectorAll('[role="alert"] button')].map((b) => b.innerText.trim()),
  };
});
await page.screenshot({ path: "/downloads/sta03-error-390.png" });
console.log(JSON.stringify(out, null, 1));
await browser.close();
