import { chromium } from "playwright";
const browser = await chromium.launch();
const out = {};
for (const [lang, path] of [["te", "/matches"], ["en", "/en/matches"]]) {
  const page = await browser.newPage({ viewport: { width: 1180, height: 1000 }, deviceScaleFactor: 2 });
  await page.addInitScript((l) => localStorage.setItem("tsap_lang", l), lang);
  await page.route("**/api/**", (r) => {
    const u = r.request().url();
    if (u.includes("verify")) return r.fulfill({ json: { valid: true, tsap_id: "MV1001" } });
    if (u.includes("/api/saved")) return r.fulfill({ json: { saved: [] } });
    if (u.includes("/api/search")) return r.fulfill({ status: 502, json: { detail: "bad gateway" } });
    return r.fulfill({ json: { success: true, saved: false, items: [], searches: [] } });
  });
  await page.goto("http://127.0.0.1:3116" + path + "?caste=Reddy&age_min=30&age_max=40", { waitUntil: "networkidle" });
  await page.waitForTimeout(2200);
  out[lang] = await page.evaluate(() => {
    const alerts = [...document.querySelectorAll('[role="alert"]')].map((a) => a.innerText.replace(/\n+/g, " | "));
    return { alerts, heading: document.querySelector("h2")?.innerText.trim(), url: location.href };
  });
  const panel = await page.evaluateHandle(() => [...document.querySelectorAll('[role="alert"]')].find((a) => /వెతుకుడు|Search results/.test(a.innerText)) || null);
  if (panel.asElement()) await panel.asElement().screenshot({ path: `/downloads/sta03-error-copy-${lang}.png` });
  await page.close();
}
console.log(JSON.stringify(out, null, 1));
await browser.close();
