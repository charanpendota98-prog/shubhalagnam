import { chromium } from "playwright";
const row = { tsap_id: "MV1001", full_name: "Fictional Candidate", age: 29, caste: "Reddy", district: "Hyderabad", state: "TS", religion: "Hindu", phone_masked: "+91 98******01" };
const stub = (r, extra) => {
  const u = r.request().url();
  if (u.includes("verify")) return r.fulfill({ json: { valid: true, tsap_id: "MV1001" } });
  if (u.includes("/api/saved")) return r.fulfill({ json: { saved: [] } });
  if (u.includes("/api/search")) return extra(r, u);
  return r.fulfill({ json: { success: true, saved: false, items: [], searches: [] } });
};
const browser = await chromium.launch();
const out = {};
{
  const page = await browser.newPage({ viewport: { width: 1180, height: 1000 }, deviceScaleFactor: 2 });
  await page.addInitScript(() => localStorage.setItem("tsap_lang", "te"));
  let release;
  const gate = new Promise((r) => { release = r; });
  await page.route("**/api/**", (r) => stub(r, async (rr) => { await gate; return rr.fulfill({ json: { results: [row], total: 1, count: 1, offset: 0, limit: 24 } }); }));
  await page.goto("http://127.0.0.1:3116/matches?caste=Reddy", { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(2500);
  out.loading = await page.evaluate(() => ({
    heading: document.querySelector("h2")?.innerText.trim(),
    busy: document.querySelector("[aria-busy]")?.getAttribute("aria-busy"),
    skeletonCards: document.querySelectorAll(".animate-pulse").length,
    emptyStateVisible: document.body.innerText.includes("సరిపోయే ప్రొఫైల్స్ ఇప్పుడు లేవు"),
    filterSelectUsable: !document.querySelector('select[aria-label="మినిమమ్ వార్షిక ఇన్‌కమ్"]')?.disabled,
  }));
  await page.screenshot({ path: "/downloads/sta02-loading-390.png" });
  release();
  await page.locator(".matches-profile-card").first().waitFor({ timeout: 15000 });
  await page.close();
}
{
  const page = await browser.newPage({ viewport: { width: 1180, height: 1000 }, deviceScaleFactor: 2 });
  await page.addInitScript(() => localStorage.setItem("tsap_lang", "te"));
  let fail = true;
  const queries = [];
  await page.route("**/api/**", (r) => stub(r, (rr, u) => {
    queries.push(u);
    if (fail) return rr.fulfill({ status: 502, json: { detail: "bad gateway" } });
    return rr.fulfill({ json: { results: [row], total: 1, count: 1, offset: 0, limit: 24 } });
  }));
  await page.goto("http://127.0.0.1:3116/matches?caste=Reddy&age_min=30&age_max=40", { waitUntil: "networkidle" });
  await page.waitForTimeout(2000);
  out.error = await page.evaluate(() => {
    const alerts = [...document.querySelectorAll('[role="alert"]')].map((a) => a.innerText.replace(/\n+/g, " | "));
    return {
      allAlerts: alerts,
      searchAlert: alerts.find((t) => t.includes("వెతుకుడు") || t.includes("సంబంధాలను")) || null,
      casteChipPresent: document.body.innerText.includes("రెడ్డి"),
      ageChipPresent: document.body.innerText.includes("30 - 40"),
      url: location.href,
    };
  });
  await page.screenshot({ path: "/downloads/sta03-error-390.png" });
  fail = false;
  const retry = page.locator('[role="alert"] button', { hasText: "మళ్లీ ప్రయత్నించండి" });
  await retry.last().click();
  await page.locator(".matches-profile-card").first().waitFor({ timeout: 15000 });
  out.error.retryRecovered = true;
  out.error.retryQuery = queries.at(-1);
  await page.close();
}
console.log(JSON.stringify(out, null, 1));
await browser.close();
