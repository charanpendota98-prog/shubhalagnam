import { chromium } from "@playwright/test";
const base = "http://127.0.0.1:3100";
const b = await chromium.launch();
for (const lang of ["en", "te"]) {
  for (const [w, h] of [[390, 844], [1280, 900]]) {
    const ctx = await b.newContext({ viewport: { width: w, height: h } });
    await ctx.addCookies([{ name: "mv_lang", value: lang, url: base }]);
    const p = await ctx.newPage();
    const errs = [];
    p.on("console", m => { if (m.type() === "error" && /hydrat/i.test(m.text())) errs.push(m.text().slice(0, 160)); });
    p.on("pageerror", e => { if (/hydrat/i.test(String(e))) errs.push(String(e).slice(0, 160)); });
    await p.goto(base + "/", { waitUntil: "load" });
    await p.waitForTimeout(2000);
    const r = await p.evaluate(() => {
      const el = document.querySelector("header");
      const html = el ? el.outerHTML : "";
      const text = el ? (el.textContent || "").replace(/\s+/g, " ").trim() : "";
      return { chars: html.length, textLen: text.length, lang: document.documentElement.dataset.lang };
    });
    console.log(`${lang} ${w}: hydrated header chars=${r.chars} text=${r.textLen} data-lang=${r.lang} hydrationErrors=${errs.length}${errs.length ? " :: " + errs[0] : ""}`);
    await ctx.close();
  }
}
await b.close();
