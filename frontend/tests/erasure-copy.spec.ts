import { test, expect } from "@playwright/test";
import { localeHref } from "./locale-href";

/**
 * What a member is told when they hide their profile, as they see it.
 *
 * The rule: hiding is not erasure. The copy must say that stored, payment, audit
 * and archive records are not erased, and it must point at the erasure route.
 * Until now that was asserted only by a static guard over the source
 * (scripts/deletion-copy-truth.test.mjs); nothing rendered it.
 */
for (const lang of ["en", "te"] as const) {
  test(`hide profile states that records are not erased ${lang}`, async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.addInitScript((l) => {
      localStorage.setItem("tsap_lang", l);
      localStorage.setItem("tsap_id", "TEST-OWNER");
    }, lang);
    await page.route("**/api/**", (r) => {
      const p = new URL(r.request().url()).pathname;
      if (p === "/api/auth/verify") return r.fulfill({ json: { valid: true, tsap_id: "TEST-OWNER" } });
      return r.fulfill({ json: { success: true, items: [], rows: [], total: 0, incoming: [], outgoing: [] } });
    });
    await page.goto(localeHref("/me", lang));
    const open = page.getByRole("button", { name: lang === "en" ? "Privacy & Export" : /గోప్యత.*ఎక్స్‌పోర్ట్/ });
    if (await open.count()) await open.first().click();
    const hide = page.getByRole("button", { name: /Hide profile from public search|ప్రొఫైల్‌ను పబ్లిక్ వెతుకుడు నుంచి దాచండి/ }).first();
    await hide.click();
    const copy = lang === "en" ? /records are not erased/i : /డిలీట్ అవ్వవు/;
    await expect(page.getByText(copy).first()).toBeVisible();
    await expect(page.getByRole("link", { name: /Privacy & grievance contact|గోప్యత, ఫిర్యాదుల/ }).first()).toHaveAttribute("href", /\/privacy/);
  });
}
