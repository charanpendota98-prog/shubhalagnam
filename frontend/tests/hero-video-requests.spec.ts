import {localeHref} from "./locale-href";
import {test,expect} from './fixtures/api-stub-guard';

/**
 * Which connections get the hero clip, and which keep the still.
 *
 * The hero paints its poster first and only then asks for a clip. The gate that decides is in
 * HeroBackdrop: save-data, slow-2g, 2g and prefers-reduced-motion keep the still; everything
 * else, 3g included, gets the clip.
 *
 * 3g used to be in the bail list and is deliberately not any more. It meant a visitor whose
 * browser rated its connection 3g saw a photograph and had no sign a clip existed, on a site
 * whose audience is mostly on mobile in India. The clip is 175 KB desktop / 97 KB phone behind a
 * poster that has already painted, so it is not the load the gate was written to protect.
 *
 * Each case is asserted separately rather than letting one stand for the others: a single
 * "not 4g" case would pass even if the gate bailed on everything.
 */
type Mode = "normal" | "reduced" | "savedata" | "2g" | "3g";

const CONNECTION: Record<Mode, { saveData: boolean; effectiveType: string } | null> = {
  normal: null,
  reduced: null,
  savedata: { saveData: true, effectiveType: "4g" },
  "2g": { saveData: false, effectiveType: "2g" },
  "3g": { saveData: false, effectiveType: "3g" },
};

for (const mode of Object.keys(CONNECTION) as Mode[]) {
  test(`video requests ${mode}`, async ({ page }) => {
    if (mode === "reduced") await page.emulateMedia({ reducedMotion: "reduce" });
    const connection = CONNECTION[mode];
    if (connection) {
      await page.addInitScript((value) => {
        Object.defineProperty(navigator, "connection", { value, configurable: true });
      }, connection);
    }

    const reqs: string[] = [];
    page.on("request", (r) => {
      if (/\/editorial\/motion\/.*\.mp4/.test(r.url())) reqs.push(r.url());
    });

    await page.setViewportSize({ width: 1280, height: 900 });
    await page.addInitScript(() => localStorage.setItem("tsap_lang", "en"));
    await page.goto(localeHref("/", "en"));
    await page.waitForTimeout(2500);

    const vids = await page.locator(".hero-bd video").count();
    const playing = vids
      ? await page.locator(".hero-bd video").first().evaluate(
          (v) =>
            new Promise((res) => {
              const a = (v as HTMLVideoElement).currentTime;
              setTimeout(() => res((v as HTMLVideoElement).currentTime > a || !(v as HTMLVideoElement).paused), 1200);
            }),
        )
      : false;

    // The poster is the element the visitor sees first, and it must be there in every case -
    // including the ones that do get the clip, because it is what paints before the clip arrives.
    const poster = await page.locator(".hero-bd img.hero-bd__media").count();
    const posterEager = await page
      .locator(".hero-bd img.hero-bd__media")
      .first()
      .evaluate((img) => (img as HTMLImageElement).loading !== "lazy" && (img as HTMLImageElement).fetchPriority !== "low");

    expect(poster, "the poster renders in every case").toBeGreaterThan(0);
    expect(posterEager, "the poster is eager, not lazy - it is the LCP element").toBe(true);

    if (mode === "normal" || mode === "3g") {
      expect(reqs.length, `${mode} requests the clip`).toBeGreaterThan(0);
      expect(vids, `${mode} mounts the clip`).toBeGreaterThan(0);
      expect(playing, `${mode} plays the clip`).toBe(true);
    } else {
      expect(reqs.length, `${mode} does not request the clip`).toBe(0);
      expect(vids, `${mode} does not mount the clip`).toBe(0);
    }
  });
}
