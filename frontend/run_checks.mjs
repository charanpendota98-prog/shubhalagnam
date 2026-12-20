import { chromium } from "playwright";
import fs from "node:fs";
import { openValidatedPage } from "./pixel_gate.mjs";
const BASE = process.env.BASE_URL || "http://127.0.0.1:3010", OUT = "/downloads/pixels";
fs.mkdirSync(OUT, { recursive: true });
const log = [];
const note = (m) => { log.push(m); console.log(m); try { fs.appendFileSync(`${OUT}/gate.log`, m + "\n"); } catch {} };
const W = Number(process.env.VP || 390);
const VP = { width: W, height: W >= 1000 ? 900 : 844 };
const browser = await chromium.launch();
{
  const g = await openValidatedPage(browser, `${BASE}/en/register`, { viewport: VP, readyMarker: "__mvRegisterFormReady" });
  note("VP " + W + " | A gate: ok=" + g.ok + " reasons=" + JSON.stringify(g.reasons));
  if (g.ok) {
    const groom = g.page.locator("button:visible").filter({ hasText: "A groom" }).first();
    await groom.click();
    await g.page.waitForTimeout(400);
    note("A aria-pressed after click: " + await groom.getAttribute("aria-pressed"));
    const box = groom.locator("xpath=../..");
    await box.screenshot({ path: `${OUT}/gate-selected-${W}.png` });
    const sizes = await g.page.evaluate(() => Array.from(document.querySelectorAll("button")).filter(b => b.offsetParent).map(b => { const s = b.querySelector("svg"); const r = s ? s.getBoundingClientRect() : null; const l = b.querySelector("div:last-child")?.textContent?.trim(); return r ? { label: l, w: Math.round(r.width), h: Math.round(r.height) } : null; }).filter(x => x && /bride|groom/i.test(x.label || "")));
    note("A glyph sizes: " + JSON.stringify(sizes));
  } else {
    note("A invalid run, console: " + JSON.stringify(g.consoleLines.slice(0, 5)));
  }
  await g.ctx.close();
}
{
  const g = await openValidatedPage(browser, `${BASE}/register`, { viewport: VP, locale: "te-IN", readyMarker: "__mvRegisterFormReady" });
  note("C gate: ok=" + g.ok + " reasons=" + JSON.stringify(g.reasons));
  if (g.ok) {
    const cards = g.page.locator("button:visible").filter({ hasText: "వధువు" });
    note("C te cards: " + await cards.count());
    if (await cards.count()) {
      const box = cards.first().locator("xpath=../..");
      await box.scrollIntoViewIfNeeded().catch(() => {});
      await box.screenshot({ path: `${OUT}/gate-reg-te-${W}.png` });
    }
  }
  await g.ctx.close();
}
{
  const g = await openValidatedPage(browser, `${BASE}/en/login`, { viewport: VP });
  note("B gate: ok=" + g.ok + " reasons=" + JSON.stringify(g.reasons));
  if (g.ok) {
    const phone = g.page.getByLabel(/Mobile Number/i).first();
    if (await phone.count()) await phone.fill("9876507777");
    const pwB = g.page.locator("button:visible", { hasText: /^Password$/ }).first();
    if (await pwB.count()) { await pwB.click(); await g.page.waitForTimeout(700); }
    const pw = g.page.locator('input[type="password"]:visible').first();
    if (await pw.count()) await pw.fill("pixel-check-123");
    await g.page.locator("button:visible", { hasText: /^Login$/ }).last().click().catch(() => {});
    await g.page.waitForTimeout(5000);
    const verify = await g.page.evaluate(async () => { const r = await fetch("/api/auth/verify", { credentials: "include" }); return r.status + " " + (await r.text()).slice(0, 80); });
    note("B verify: " + verify);
    await g.page.goto(`${BASE}/en/me?panel=edit`, { waitUntil: "networkidle", timeout: 45000 }).catch(() => {});
    await g.page.waitForSelector("#me-gender", { timeout: 30000 }).catch(() => note("B #me-gender absent"));
    const sel = g.page.locator("#me-gender");
    if (await sel.count()) {
      await sel.scrollIntoViewIfNeeded().catch(() => {});
      await sel.locator("xpath=..").screenshot({ path: `${OUT}/gate-me-gender-${W}.png` });
      note("B me options: " + JSON.stringify(await sel.locator("option").allInnerTexts()));
    }
    const q = g.page.getByText("You are listed as a bride. Is that right?").first();
    if (await q.count()) {
      await q.scrollIntoViewIfNeeded().catch(() => {});
      await q.locator("xpath=..").screenshot({ path: `${OUT}/gate-panel-question-${W}.png` });
      note("B panel question: captured");
    } else note("B panel question absent");
  }
  await g.ctx.close();
}

await browser.close();
