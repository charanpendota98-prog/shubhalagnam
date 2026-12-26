import { expect, test } from "@playwright/test";

/**
 * The Profile ID field must have room for its own placeholder.
 *
 * The defect this guards: the field was capped at 224px while the placeholder it ships
 * ("Your registered Profile ID", and its Telugu form) needs more text room than that,
 * so it was cut off mid-word in the one field a signed-out member is meant to type
 * into. On a phone it read "Your registered Profi"; the cap was width-independent, so
 * it clipped on a laptop too.
 *
 * This measures the two numbers rather than asserting a class, a breakpoint or a
 * layout mode. Available room is the input's own width minus its horizontal padding;
 * the requirement is the placeholder measured in the field's own computed font. If the
 * field is widened by some other change, or the placeholder is shortened, this goes
 * green on its own; if either regresses, it prints both numbers and the field's width.
 */
const ROUTES = ["/en/requests", "/requests"];
const WIDTHS = [320, 390, 480, 768, 1280];

for (const route of ROUTES) {
  for (const width of WIDTHS) {
    test(`the profile ID placeholder fits its field: ${route} @${width}`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.goto(route);
      const input = page.locator("input#requests-profile-id");
      await expect(input).toBeVisible();

      const measured = await input.evaluate((element: HTMLInputElement) => {
        const style = getComputedStyle(element);
        const box = element.getBoundingClientRect();
        const canvas = document.createElement("canvas").getContext("2d");
        if (!canvas) throw new Error("no 2d context, so the placeholder cannot be measured");
        canvas.font = `${style.fontStyle} ${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
        const padding = parseFloat(style.paddingLeft) + parseFloat(style.paddingRight);
        return {
          placeholder: element.placeholder,
          fieldWidth: Math.round(box.width),
          padding: Math.round(padding),
          available: Math.round(box.width - padding),
          needed: Math.round(canvas.measureText(element.placeholder).width),
        };
      });

      console.log(
        `[${route} @${width}px] field ${measured.fieldWidth}px wide, ${measured.padding}px padding, ` +
          `${measured.available}px for text; placeholder "${measured.placeholder}" needs ${measured.needed}px`,
      );

      expect(
        measured.available,
        `the field gives ${measured.available}px of text room (${measured.fieldWidth}px wide, ` +
          `${measured.padding}px padding) but "${measured.placeholder}" needs ${measured.needed}px at ${width}px`,
      ).toBeGreaterThanOrEqual(measured.needed);
    });
  }
}
