import { test, expect } from './fixtures/api-stub-guard';
import packagesFixture from "./fixtures/vendor-packages.json";

/**
 * The directory empty-state CTA names the cheapest listing.
 *
 * Share kits (a one-day promo share kit, a status share kit) are sold on the
 * same page but they are not directory listings, so their prices must not set
 * the "from ₹…" figure. The fixture is the backend's real PACKAGES payload; it
 * carries a share kit cheaper than every listing, which is what makes this test
 * able to tell the two calculations apart.
 */

const SHARE_KIT_CODES = ["V_SINGLE_POST", "V_STATUS_BLAST"];

const prices = (packagesFixture.packages as Array<{ code: string; price: number }>).map((p) => ({
  code: p.code,
  price: Number(p.price),
}));
const listingPrices = prices.filter((p) => !SHARE_KIT_CODES.includes(p.code)).map((p) => p.price);
const cheapestListing = Math.min(...listingPrices);
const cheapestOfAny = Math.min(...prices.map((p) => p.price));

test.use({ viewport: { width: 430, height: 950 } });

test("empty-state CTA prices the cheapest listing, not a share kit", async ({ page }) => {
  // The fixture only means something if a share kit is actually cheaper.
  expect(cheapestOfAny).toBeLessThan(cheapestListing);

  await page.route("**/api/vendors/categories", (r) =>
    r.fulfill({ json: { categories: [{ key: "pandit", en: "Pandit / Priest", te: "పండితులు (పురోహితులు)", icon: "🕉️" }] } }),
  );
  await page.route("**/api/vendors/packages", (r) => r.fulfill({ json: packagesFixture }));
  await page.route(/\/api\/vendors(\?.*)?$/, (r) => r.fulfill({ json: { success: true, vendors: [] } }));

  await page.goto("/vendors", { waitUntil: "domcontentloaded" });

  const cta = page.getByRole("link", { name: new RegExp(`₹${cheapestListing} `) });
  await expect(cta).toBeVisible({ timeout: 20_000 });
  await expect(cta).toContainText("నమోదు చేయండి");
  // Scoped to the CTA: the site footer carries its own hardcoded advertising
  // price, which is a different claim and not this page's listing figure.
  await expect(cta).not.toContainText(`₹${cheapestOfAny}`);
});
