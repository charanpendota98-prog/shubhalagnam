import { chromium } from "playwright";
const browser = await chromium.launch();
const out = {};
for (const width of [390, 1280]) {
  const page = await browser.newPage({ viewport: { width, height: width === 390 ? 844 : 900 }, deviceScaleFactor: 2 });
  await page.addInitScript(() => localStorage.setItem("tsap_lang", "te"));
  await page.route("**/api/**", (r) => (r.request().url().includes("verify") ? r.fulfill({ status: 401, json: { valid: false } }) : r.fulfill({ json: { success: true, items: [], castes: [], districts: [], searches: [] } })));
  await page.goto("http://127.0.0.1:3116/matches", { waitUntil: "networkidle" });
  await page.waitForTimeout(1200);
  out[width] = await page.evaluate(() => {
    const reg = [...document.querySelectorAll(".mv-gate-first-frame a")].find((a) => (a.getAttribute("href") || "").includes("register"));
    const login = [...document.querySelectorAll(".mv-gate-first-frame a")].find((a) => (a.getAttribute("href") || "").includes("login"));
    const search = document.querySelector('input[type=text]');
    const r = reg?.getBoundingClientRect(), l = login?.getBoundingClientRect(), s = search?.getBoundingClientRect();
    return {
      viewport: window.innerHeight,
      registerBottom: Math.round(r?.bottom || 0),
      loginBottom: Math.round(l?.bottom || 0),
      searchTop: Math.round(s?.top || 0),
      registerAboveFold: (r?.bottom || 0) <= window.innerHeight,
      searchBoxVisible: (s?.top || 0) < window.innerHeight,
      heroVisible: Boolean(document.querySelector(".mv-pending-first-frame")?.offsetParent),
      gateVisible: Boolean(document.querySelector(".mv-gate-first-frame")?.offsetParent),
    };
  });
  await page.screenshot({ path: `/downloads/gate-b2-${width}.png` });
  await page.close();
}
console.log(JSON.stringify(out, null, 1));
await browser.close();
