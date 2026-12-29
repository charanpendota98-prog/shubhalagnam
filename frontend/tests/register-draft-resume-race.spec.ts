import { test, expect, chromium } from "@playwright/test";
import fs from "node:fs";

/**
 * Resuming a saved draft must not overwrite it.
 *
 * The autosave effect writes the form and its step 700ms after any change. When a member
 * taps Resume, the resumed form and step arrive as state updates while the guard that
 * protects the draft is being dropped, and under renderer contention the debounced write
 * lands with the pre-resume form and step: an empty step-1 draft on top of the saved
 * answers. This spec reproduces the contention that exposes it, four throttled renderers at
 * once, because a single fast renderer does not reach the window and would pass without the
 * fix.
 */
const BASE = process.env.RACE_BASE_URL || "http://127.0.0.1:3100";
const BROWSERS = Number(process.env.RACE_BROWSERS || 4);
const CPU = Number(process.env.RACE_CPU || 6);
const TAG = process.env.RACE_TAG || "run";
const OUT = "artifacts/register-draft-race";
fs.mkdirSync(OUT, { recursive: true });

/**
 * A RED HERE MUST MEAN THE DRAFT WAS DESTROYED, NOTHING ELSE.
 *
 * This spec launches its own browsers against BASE rather than using the runner's
 * baseURL, and BASE defaults to port 3100. Run against a server on any other port and
 * all four tests failed with ERR_CONNECTION_REFUSED - a red that reads as "resuming
 * overwrites the saved draft" and actually means "nothing was listening". That is worse
 * than having no spec, because the next person learns to ignore this one.
 *
 * So the base is checked once, before a single assertion, and an unreachable base is its
 * own named failure that says nothing was measured.
 */
test.beforeAll(async () => {
  let status = 0;
  try {
    const response = await fetch(`${BASE}/register`, { redirect: "manual" });
    status = response.status;
  } catch (error) {
    throw new Error(
      `RACE_BASE_URL is not reachable at ${BASE} (${error}). This spec runs its own browsers ` +
      `against RACE_BASE_URL, which defaults to port 3100. Set RACE_BASE_URL to the server ` +
      `under test. NOTHING ABOUT THE DRAFT WAS MEASURED.`,
    );
  }
  if (status >= 400) {
    throw new Error(
      `RACE_BASE_URL ${BASE}/register answered ${status}. This spec needs the register page. ` +
      `NOTHING ABOUT THE DRAFT WAS MEASURED.`,
    );
  }
});

const DRAFT = {
  full_name: "Fictional Review", gender: "Groom", dob: "1995-05-12",
  height: "5 ft 6 in (168 cm)", marital_status: "Pelli Kaledu", religion: "Hindu",
  caste: "Kapu", work_type: "Software / IT / Tech", education: "B.Tech / B.E.",
  job: "Software Engineer", salary: "Not applicable", state: "TS", district: "Hyderabad",
  phone: "9000000001", birth_time: "12:34", gothram: "HINDU_DRAFT_REFERENCE",
  star: "Ashwini", rasi: "Mesha", moola_nakshatram: "Yes", dosham: "Draft reference",
};

async function resumeOnce(index: number, width: number) {
  const browser = await chromium.launch({ executablePath: process.env.PLAYWRIGHT_CHROMIUM_PATH });
  const page = await browser.newPage({ viewport: { width, height: width < 500 ? 844 : 1000 } });
  const cdp = await page.context().newCDPSession(page);
  await cdp.send("Emulation.setCPUThrottlingRate", { rate: CPU });
  await page.addInitScript((d) => {
    localStorage.setItem("tsap_lang", "en");
    localStorage.setItem("shubhalagnam_reg_draft_v6", JSON.stringify({ step: 2, data: d }));
  }, DRAFT);
  await page.route("**/api/**", (r) => r.request().method() === "GET"
    ? r.fulfill({ json: { success: true, items: [], castes: [], subcastes: [], districts: ["Hyderabad"], password_login: true, phone_otp: false, passkeys_configured: false } })
    : r.abort());
  await page.goto(`${BASE}/en/register`, { waitUntil: "load", timeout: 45000 });
  await page.getByRole("button", { name: "Resume", exact: true }).click({ timeout: 30000 });
  await page.waitForTimeout(2000);
  const stored = await page.evaluate(() => {
    try {
      const d = JSON.parse(localStorage.getItem("shubhalagnam_reg_draft_v6") || "{}");
      return { step: d.step ?? null, name: d?.data?.full_name ?? null };
    } catch { return { step: "parse-error", name: null }; }
  });
  await page.getByRole("button", { name: /5-step full registration/ }).click();
  await page.waitForTimeout(1500);
  const header = ((await page.locator(".mv-register-step-header h2").textContent().catch(() => "")) || "").trim();
  await page.screenshot({ path: `${OUT}/${TAG}-${width}-${index}.png`, animations: "disabled" });
  await browser.close();
  return { index, width, stored, header };
}

for (const width of [390, 1280]) {
  test(`resuming a step-2 draft keeps it, ${BROWSERS} throttled renderers at ${width}`, async () => {
    const runs = await Promise.all(Array.from({ length: BROWSERS }, (_, i) => resumeOnce(i + 1, width)));
    for (const r of runs) {
      expect.soft(r.stored, `renderer ${r.index} stored draft`).toEqual({ step: 2, name: "Fictional Review" });
      expect.soft(r.header, `renderer ${r.index} opened step`).toContain("Step 2 of 5");
    }
    const good = runs.filter((r) => r.stored.step === 2 && r.stored.name === "Fictional Review" && /Step 2/.test(r.header)).length;
    expect(good, `${good} of ${BROWSERS} resumed cleanly`).toBe(BROWSERS);
  });
}

/**
 * The worse case, and the one the first version of this file missed: a member opens the
 * register page, sees "a saved draft is available", and closes it without answering. The
 * draft has to still be there. The write that destroys it is scheduled when the page mounts
 * and fires 700ms later with the values captured at schedule time, so on a slow renderer it
 * lands while the member is still reading. This watches the stored draft for a window rather
 * than sleeping a fixed time and hoping: any change at all is the failure.
 */
const WATCH_MS = Number(process.env.RACE_WATCH_MS || 25000);

async function openAndLeaveOnce(index: number, width: number) {
  const browser = await chromium.launch({ executablePath: process.env.PLAYWRIGHT_CHROMIUM_PATH });
  const page = await browser.newPage({ viewport: { width, height: width < 500 ? 844 : 1000 } });
  const cdp = await page.context().newCDPSession(page);
  await cdp.send("Emulation.setCPUThrottlingRate", { rate: CPU });
  await page.addInitScript((d) => {
    localStorage.setItem("tsap_lang", "en");
    localStorage.setItem("shubhalagnam_reg_draft_v6", JSON.stringify({ step: 2, data: d }));
  }, DRAFT);
  await page.route("**/api/**", (r) => r.request().method() === "GET"
    ? r.fulfill({ json: { success: true, items: [], castes: [], subcastes: [], districts: ["Hyderabad"], password_login: true, phone_otp: false, passkeys_configured: false } })
    : r.abort());
  const read = () => page.evaluate(() => {
    try {
      const d = JSON.parse(localStorage.getItem("shubhalagnam_reg_draft_v6") || "{}");
      return { step: d.step ?? null, name: d?.data?.full_name ?? null };
    } catch { return { step: "parse-error", name: null }; }
  });
  await page.goto(`${BASE}/en/register`, { waitUntil: "load", timeout: 45000 });
  const first = await read();
  const started = Date.now();
  const changes: unknown[] = [];
  while (Date.now() - started < WATCH_MS) {
    await page.waitForTimeout(250);
    const now = await read();
    if (now.step !== first.step || now.name !== first.name) {
      changes.push({ at: Date.now() - started, ...now });
      break;
    }
  }
  // The banner is still there: the page itself still believes a draft exists.
  const resumeStillOffered = await page.getByRole("button", { name: "Resume", exact: true }).isVisible().catch(() => false);
  await browser.close();
  return { index, width, first, changes, resumeStillOffered };
}

for (const width of [390, 1280]) {
  test(`opening the register page and touching nothing leaves the draft alone, ${BROWSERS} throttled renderers at ${width}`, async () => {
    const runs = await Promise.all(Array.from({ length: BROWSERS }, (_, i) => openAndLeaveOnce(i + 1, width)));
    for (const r of runs) {
      expect.soft(r.first, `renderer ${r.index} starts with the saved draft`).toEqual({ step: 2, name: "Fictional Review" });
      expect.soft(r.changes, `renderer ${r.index} must not rewrite the draft while the member reads`).toEqual([]);
      expect.soft(r.resumeStillOffered, `renderer ${r.index} still offers Resume`).toBe(true);
    }
  });
}
