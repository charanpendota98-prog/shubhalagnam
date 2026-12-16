import { chromium } from "playwright";
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 });
await page.addInitScript(() => localStorage.setItem("tsap_lang", "te"));
await page.route("**/api/**", (r) => (r.request().url().includes("verify") ? r.fulfill({ status: 401, json: { valid: false } }) : r.fulfill({ json: { success: true, items: [], castes: [], districts: [], searches: [] } })));
await page.goto("http://127.0.0.1:3116/matches", { waitUntil: "networkidle" });
await page.waitForTimeout(1200);
const out = await page.evaluate(() => {
  const sort = document.querySelector('select[aria-label="క్రమబద్ధీకరణ"]');
  const bar = [...document.querySelectorAll("*")].filter((n) => getComputedStyle(n).position === "fixed" && n.getBoundingClientRect().top > 600).sort((a, b) => b.getBoundingClientRect().top - a.getBoundingClientRect().top)[0];
  const s = sort.getBoundingClientRect(), b = bar.getBoundingClientRect();
  const reg = [...document.querySelectorAll(".mv-gate-first-frame a")].find((a) => (a.getAttribute("href") || "").includes("register")).getBoundingClientRect();
  return { sortTop: Math.round(s.top), sortBottom: Math.round(s.bottom), barTop: Math.round(b.top), occludedPx: Math.max(0, Math.round(s.bottom - b.top)), registerBottom: Math.round(reg.bottom), viewport: window.innerHeight };
});
console.log(JSON.stringify(out));
await page.screenshot({ path: "/downloads/gate-b3-390.png" });
await browser.close();
