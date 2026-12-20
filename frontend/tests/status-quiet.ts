import { expect, type Page } from "@playwright/test";

/**
 * The page's list status region must be present and quiet.
 * ---------------------------------------------------------------------------
 * The three list pages (/requests, /shortlist, /saved-searches) now own one
 * persistent live region that reports the list read (ListStatusAnnouncer). It
 * is in the DOM before the read starts and stays after it ends, so "no status
 * region is present" stopped being a usable way to say "nothing is loading":
 * the region is always there.
 *
 * The replacement is the state the region carries, not its absence. The
 * component exposes `data-state`, so a spec can assert "the list is not
 * announcing a load" without pinning either locale's prose - a prose pin is
 * what went stale three times tonight.
 *
 * Note on the wording: on a page whose list has loaded, the region's text is
 * NOT empty - it holds the loaded message, which is the whole point of the
 * patch. So "quiet" here means "not announcing a load", which is exactly what
 * the old absence checks were guarding (a rejected write must not leave the
 * page loading), and it is strictly stronger than absence was.
 */
export async function expectStatusQuiet(page: Page, scope: string) {
  const region = page.locator(scope).getByTestId("list-status");
  await expect(region, "the page's list status region must exist in this scope").toHaveCount(1);
  await expect(region, "a write that failed must not leave the list announcing a load").not.toHaveAttribute("data-state", "loading");
}
