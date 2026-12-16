import { chromium } from "playwright";
const browser = await chromium.launch();
const out = {};
for (const lang of ["te"]) {
  for (const width of [390, 1280]) {
    const page = await browser.newPage({ viewport: { width, height: width === 390 ? 844 : 900 }, deviceScaleFactor: 2 });
    await page.addInitScript((l) => localStorage.setItem("tsap_lang", l), lang);
    await page.route("**/api/**", (r) => (r.request().url().includes("verify") ? r.fulfill({ status: 401, json: { valid: false } }) : r.fulfill({ json: { success: true, items: [], castes: [], districts: [], searches: [] } })));
    await page.goto("http://127.0.0.1:3116/matches", { waitUntil: "networkidle" });
    await page.waitForTimeout(1200);
    out[`${width}`] = await page.evaluate(() => {
      const card = document.querySelector(".mv-gate-first-frame .mv-stage") || document.querySelector(".mv-gate-first-frame > div");
      const box = card?.getBoundingClientRect();
      const h1 = [...document.querySelectorAll("h1, h2")].map((n) => n.innerText.trim()).filter(Boolean).slice(0, 3);
      const actions = [...document.querySelectorAll(".mv-gate-first-frame a")].map((a) => ({ text: a.innerText.trim(), href: a.getAttribute("href"), filled: /bg-\[#F2C14E\]/.test(a.className) }));
      const controls = {
        search: Boolean(document.querySelector('input[type=text]')),
        filtersButton: Boolean([...document.querySelectorAll("button")].find((b) => /ఫిల్టర్లు/.test(b.innerText))),
        sort: Boolean(document.querySelector('select[aria-label="క్రమబద్ధీకరణ"]')),
      };
      return { cardTop: Math.round(box?.top || 0), cardBottom: Math.round(box?.bottom || 0), headings: h1, actions, controls, gateCardVisible: Boolean(document.querySelector(".mv-gate-first-frame .mv-stage")) };
    });
    await page.screenshot({ path: `/downloads/gate-b-${width}.png` });
    if (width === 390) {
      const home = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 });
      await home.addInitScript((l) => localStorage.setItem("tsap_lang", l), lang);
      await home.goto("http://127.0.0.1:3116/", { waitUntil: "networkidle" });
      await home.waitForTimeout(1200);
      await home.screenshot({ path: "/downloads/home-hero-390.png" });
      await home.close();
    }
    await page.close();
  }
}
console.log(JSON.stringify(out, null, 1));
await browser.close();
