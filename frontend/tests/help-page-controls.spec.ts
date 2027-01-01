import { test, expect } from './fixtures/api-stub-guard';

/**
 * /help is the page the header's Help control points at, and nothing measured it.
 * ---------------------------------------------------------------------------
 * tests/ had no spec for /help and gate-parity.json had no entry for one, so the page was
 * covered by nothing at all. Two defects lived there for that reason:
 *
 *   1. the "Still stuck?" box promised a ticket "right here" and its only control was a link
 *      labelled "Help centre" whose href was /help - the page the visitor was already on, so
 *      the one control in the box reloaded the page it was on and no ticket could be raised;
 *   2. the header launcher was a button with no handler before hydration, so the first tap on
 *      the page's own help control did nothing (that one is support-bot-launcher-arrival.spec.ts,
 *      which does measure it).
 *
 * WHY THIS SPEC ASSERTS TWO THINGS AND NOT ONE. A spec that only checked "the box has a
 * control" would have PASSED ON THE BROKEN PAGE: the self-link to /help was also "a control in
 * the box". The assertion that can tell the broken page from the fixed one is behavioural - of
 * the controls in that box, exactly one opens the support panel - plus the structural one that
 * no control in the page's own content points back at the page's own route. Either assertion
 * alone is decoration: the first passes on a page whose box opens a panel and also links to
 * itself somewhere else, and the second passes on a box whose only control goes nowhere.
 *
 * WHAT IS DELIBERATELY NOT ASSERTED. Nothing about the sentence above the control. It promised
 * a 24-hour ticket reply and the ticket path honours no such commitment, but copy is measured
 * elsewhere (scripts/copy-pins-gate.mjs, the copy-string sweeps); pinning the wording here
 * would make a copy change fail a control test and teach the next person to edit the test.
 *
 * THE CHROME IS CARVED OUT OF THE SELF-LINK ASSERTION, AND ONLY THE CHROME. On /help the
 * header's own navigation carries a Help entry (aria-current="page" on this page) and, since
 * #871, a launcher anchor whose href is /help so a tap that lands before hydration goes to a
 * real page instead of nowhere. Both point at /help from /help by design, on every route. So
 * the carve-out is "inside <header> or <footer>", it is named in the failure message, and the
 * assertion refuses to pass when the carve-out has swallowed everything: if no anchor on the
 * document points at /help at all, the test says so rather than reporting a clean page.
 */

const CONFIG_ON = JSON.stringify({
  success: true,
  enabled: true,
  support_email: "",
  chips: ["register", "plans", "referral", "safety", "human"],
});

/** Telugu is served at /help, English at /en/help; both render the same client component. */
const PAGES = [
  { lang: "te", path: "/help" },
  { lang: "en", path: "/en/help" },
] as const;

/** The two widths the page is measured at: the phone layout and the desktop one. */
const WIDTHS = [390, 1280] as const;

/** The box, by the id its heading carries, so a renamed heading fails instead of passing. */
const BOX = 'section[aria-labelledby="help-unanswered"]';

/** Every control in a box, including the one that is only a link - which is the whole point. */
const CONTROL = 'a[href], area[href], button, [role="button"], [role="link"]';

/** The panel, by role and name. NOT `div[data-support-bot]`: the closed state renders a slot
 *  div that carries the same attribute, so that selector is visible whether the panel is open
 *  or not and would report an opener for a control that did nothing. */
const PANEL = 'section[role="dialog"][aria-label="Help chat"], section[role="dialog"][aria-label="హెల్ప్ chat"]';

/** The page's own route in both locales. A control on /help may point at neither. */
const SELF_PATHS = ["/help", "/en/help"];

for (const { lang, path } of PAGES) {
  for (const width of WIDTHS) {
    test(`the still-stuck box has exactly one control that opens the support panel (${lang}, ${width})`, async ({
      page,
    }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.route("**/api/support-bot/config", (route) =>
        route.fulfill({ status: 200, contentType: "application/json", body: CONFIG_ON }),
      );

      await page.goto(path);
      const box = page.locator(BOX);
      await expect(box, `${path} at ${width}: the still-stuck box is not on the page`).toBeVisible();
      await expect(
        page.locator(PANEL),
        `${path} at ${width}: the support panel was already open, so a click cannot be what opens it`,
      ).toBeHidden();

      const controls = box.locator(CONTROL);
      const total = await controls.count();
      expect(total, `${path} at ${width}: the still-stuck box carries no control at all`).toBeGreaterThan(0);

      // Each control is pressed from a fresh load. One of them is a link, and following it
      // would decide what the next press sees; the question is per control - does pressing
      // this one open the panel - not "did anything on this page eventually open it".
      const pressed: string[] = [];
      const openers: string[] = [];
      for (let index = 0; index < total; index += 1) {
        await page.goto(path);
        const candidate = page.locator(BOX).locator(CONTROL).nth(index);
        const name = await candidate.evaluate((element) => {
          const label = (element.getAttribute("aria-label") ?? element.textContent ?? "").trim().replace(/\s+/g, " ");
          return `<${element.tagName.toLowerCase()}> "${label.slice(0, 60)}" href=${element.getAttribute("href") ?? "-"}`;
        });
        pressed.push(name);

        // A click on a link tears the page down under the click; that is the link navigating,
        // which is not an opener, so the error is recorded rather than thrown.
        const clickError = await candidate
          .click()
          .then(() => "")
          .catch((error: Error) => String(error.message).split("\n")[0].slice(0, 80));
        // A link navigates and the panel never appears; a control wired to the panel opens it.
        // 1.5s is the panel's own first-render budget, not a network wait: it is client state.
        const opened = await page
          .locator(PANEL)
          .waitFor({ state: "visible", timeout: 1_500 })
          .then(() => true)
          .catch(() => false);
        if (opened) openers.push(clickError ? `${name} (click reported: ${clickError})` : name);
      }

      expect(
        openers,
        `${path} at ${width}: the still-stuck box must have exactly one control that opens the ` +
          `support panel. Controls pressed: ${pressed.join(" | ")}`,
      ).toHaveLength(1);
    });

    test(`no control in the page's own content points at /help or /en/help (${lang}, ${width})`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.goto(path);

      // Read every link on the document once, with where it points and whether it belongs to
      // the site's chrome. Doing this in the page keeps the carve-out visible as one predicate
      // rather than as a chain of locator exclusions nobody can audit.
      const links = await page.evaluate((selfPaths: string[]) => {
        const found: { where: "chrome" | "content"; label: string; href: string }[] = [];
        for (const element of Array.from(document.querySelectorAll("a[href], area[href], [role='link']"))) {
          const raw = element.getAttribute("href") ?? "";
          if (!raw) continue;
          // A fragment-only href is an in-page anchor, not a navigation: new URL("#x", here)
          // resolves to the pathname of the page itself, so it is reported as a link to itself.
          if (raw.trim().startsWith("#")) continue;
          let pathname: string;
          try {
            pathname = new URL(raw, window.location.href).pathname.replace(/\/+$/, "") || "/";
          } catch {
            continue;
          }
          if (!selfPaths.includes(pathname)) continue;
          const label = (element.getAttribute("aria-label") ?? element.textContent ?? "").trim().replace(/\s+/g, " ");
          found.push({
            where: element.closest("header, footer") ? "chrome" : "content",
            label: `<${element.tagName.toLowerCase()}> "${label.slice(0, 60)}"`,
            href: pathname,
          });
        }
        return found;
      }, SELF_PATHS);

      const inContent = links.filter((link) => link.where === "content");
      expect(
        inContent,
        `${path} at ${width}: controls in the page's own content point at the page's own route, ` +
          `which is a link to itself and was the defect: ${JSON.stringify(inContent)}`,
      ).toEqual([]);

      // The carve-out above must not be able to pass by measuring nothing: the chrome does
      // link to /help (the nav entry, the launcher), so a document with no such link at all
      // means the page changed shape and this assertion stopped looking at anything.
      expect(
        links.length,
        `${path} at ${width}: no link on the document points at /help or /en/help, so the ` +
          "content assertion above is measuring an empty set",
      ).toBeGreaterThan(0);
    });
  }
}
