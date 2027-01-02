import type {Page} from '@playwright/test';

/**
 * Wait until the register page's handlers are actually attached.
 *
 * The page ships its own signal, and it is the only honest one. `window.__mvRegisterFormReady`
 * starts false in the server HTML - it is the flag the inline guard in
 * `src/app/(telugu)/register/page.tsx` reads to stop Enter doing a native GET before React is
 * live - and the client's mount effect flips it true in the same breath as that guard. So this
 * waits for the page saying "the form is live", not for a timer's guess and not for
 * `networkidle`, which is a guess about a different thing.
 *
 * Why a spec needs it. A click that lands before hydration is a silent no-op: the handler is
 * not attached, so nothing happens and nothing errors. A spec that clicks first and asserts
 * second therefore has two failure modes, and only one of them is loud. On 2027-01-01 the
 * register census failed this way on /en/register - the panel never rendered and the assertion
 * timed out, which is the loud one. The quiet one is the same no-op inside a spec asserting
 * something already true on load: it reports that the page works when the click never happened.
 * The census exists to prove every register line reaches its element, so it must not be able to
 * pass by accident.
 */
export async function waitForRegisterReady(page: Page, timeoutMs?: number): Promise<void> {
  await page.waitForFunction(
    () => (window as unknown as {__mvRegisterFormReady?: boolean}).__mvRegisterFormReady === true,
    undefined,
    timeoutMs ? {timeout: timeoutMs} : undefined,
  );
}
