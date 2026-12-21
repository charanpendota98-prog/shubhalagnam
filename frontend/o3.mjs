import { chromium } from "playwright";
const browser = await chromium.launch();
const out = {};
for (const h of [844, 780, 900]) {
  const page = await browser.newPage({ viewport: { width: 390, height: h }, deviceScaleFactor: 2 });
  await page.addInitScript(() => localStorage.setItem("tsap_lang", "te"));
  await page.route("**/api/**", (r) => (r.request().url().includes("verify") ? r.fulfill({ status: 401, json: { valid: false } }) : r.fulfill({ json: { success: true, items: [], castes: [], districts: [], searches: [] } })));
  await page.goto("http://127.0.0.1:3116/matches", { waitUntil: "networkidle" });
  await page.waitForTimeout(1000);
  out[h] = await page.evaluate(() => {
    const sort = document.querySelector('select[aria-label="క్రమబద్ధీకరణ"]');
    const bar = [...document.querySelectorAll("*")].filter((n) => getComputedStyle(n).position === "fixed" && n.getBoundingClientRect().top > innerHeight - 200).sort((a, b) => b.getBoundingClientRect().top - a.getBoundingClientRect().top)[0];
    const s = sort.getBoundingClientRect(), b = bar.getBoundingClientRect();
    return { sortBottom: Math.round(s.bottom), barTop: Math.round(b.top), occludedPx: Math.max(0, Math.round(s.bottom - b.top)) };
  });
  if (h === 844) await page.screenshot({ path: "/downloads/gate-b3-390.png" });
  await page.close();
}
console.log(JSON.stringify(out));
await browser.close();
