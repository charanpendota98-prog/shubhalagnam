import { chromium } from "playwright";
const row = { tsap_id: "MV1001", full_name: "Fictional Candidate", age: 29, caste: "Reddy", district: "Hyderabad", state: "TS", religion: "Hindu", phone_masked: "+91 98******01" };
const search = { results: [row], total: 1, count: 1, offset: 0, limit: 24 };
const browser = await chromium.launch();
const out = {};
for (const lang of ["en", "te"]) {
  const page = await browser.newPage({ viewport: { width: 1280, height: 1000 }, deviceScaleFactor: 2 });
  await page.addInitScript((l) => localStorage.setItem("tsap_lang", l), lang);
  await page.route("**/api/**", (r) => {
    const u = r.request().url();
    if (u.includes("verify")) return r.fulfill({ json: { valid: true, tsap_id: "MV1001" } });
    if (u.includes("/api/search")) return r.fulfill({ json: search });
    return r.fulfill({ json: { success: true, saved: false, items: [], searches: [] } });
  });
  await page.goto("http://127.0.0.1:3116" + (lang === "te" ? "/matches" : "/en/matches"), { waitUntil: "networkidle" });
  await page.locator(".matches-profile-card").first().waitFor({ timeout: 25000 });
  await page.waitForTimeout(600);
  out[lang] = await page.evaluate(() => {
    const rows = [...document.querySelectorAll("label")].map((l) => (l.innerText || "").trim().replace(/\n+/g, " ")).filter((t) => t.length > 2);
    const repeated = rows.filter((t) => { const m = t.match(/^(.+?)\s*\((.+)\)$/); return m && m[1].trim() === m[2].trim(); });
    return { repeated, listRowCount: rows.length };
  });
  if (lang === "te") {
    const box = page.getByPlaceholder("జిల్లా వెతకండి...");
    await box.fill("Other");
    await page.waitForTimeout(400);
    const handle = await page.evaluateHandle(() => {
      const label = [...document.querySelectorAll("label")].find((n) => (n.innerText || "").includes("Other"));
      return label?.closest(".overflow-y-auto") || label?.parentElement?.parentElement || null;
    });
    if (handle.asElement()) await handle.asElement().screenshot({ path: "/downloads/twin-other-te.png" });
    out.otherRow = await page.evaluate(() => [...document.querySelectorAll("label")].map((l) => (l.innerText || "").trim()).filter((t) => t.includes("Other")).slice(0, 3));
  }
  await page.close();
}
console.log(JSON.stringify(out, null, 1));
await browser.close();
