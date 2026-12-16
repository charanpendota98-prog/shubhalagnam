import { chromium } from "playwright";
const browser = await chromium.launch();
const out = {};
for (const [lang, path] of [["te", "/matches"], ["en", "/en/matches"]]) {
  const page = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 });
  await page.addInitScript((l) => localStorage.setItem("tsap_lang", l), lang);
  await page.route("**/api/**", (r) => {
    const u = r.request().url();
    if (u.includes("verify")) return r.fulfill({ status: 401, json: { valid: false } });
    return r.fulfill({ json: { success: true, items: [], castes: [], districts: [], searches: [] } });
  });
  await page.goto("http://127.0.0.1:3116" + path, { waitUntil: "networkidle" });
  await page.waitForTimeout(900);
  out[lang] = await page.evaluate(() => {
    const header = document.querySelector("header");
    const pills = [...(header?.querySelectorAll("a") || [])].map((a) => ({ text: a.innerText.trim(), href: a.getAttribute("href") }));
    const input = document.querySelector("input[type=text]");
    return {
      headerRegisterPill: pills.filter((p) => /రిజిస్టర్|Register/.test(p.text) && p.href?.includes("register")),
      headerLogin: pills.filter((p) => /లాగిన్|Login/.test(p.text)),
      searchPlaceholder: input?.getAttribute("placeholder"),
      searchLabel: input?.getAttribute("aria-label"),
    };
  });
  await page.close();
}
console.log(JSON.stringify(out, null, 1));
await browser.close();
