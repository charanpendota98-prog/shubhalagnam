import { chromium } from "playwright";
const browser = await chromium.launch();
const out = {};
for (const path of ["/", "/about", "/matches"]) {
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
  await page.addInitScript(() => localStorage.setItem("tsap_lang", "en"));
  await page.route("**/api/**", (r) => (r.request().url().includes("verify") ? r.fulfill({ status: 401, json: { valid: false } }) : r.fulfill({ json: { success: true, items: [], castes: [], districts: [], searches: [] } })));
  await page.goto("http://127.0.0.1:3116" + path, { waitUntil: "networkidle" });
  await page.waitForTimeout(700);
  out[path] = await page.evaluate(() => [...document.querySelectorAll("header a")].filter((a) => (a.getAttribute("href") || "").includes("register")).map((a) => a.innerText.trim()));
  await page.close();
}
console.log(JSON.stringify(out));
await browser.close();
