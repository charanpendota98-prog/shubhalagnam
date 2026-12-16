/**
 * The review panel's save state machine, kept out of the component so it can be
 * tested without a browser, a backend or a seeded member.
 *
 * Pure by construction: it takes the two calls it needs and the timeout as
 * arguments, imports nothing from the app, and never touches fetch, timers or
 * the DOM itself. That is what makes the tests real rather than a mock of the
 * thing under test.
 *
 * Why this exists: the panel used to await onSave with no try, no catch and no
 * timeout. A rejection escaped, the state stayed at "saving", and because the
 * button's disabled condition includes that state the member was left pressing
 * a dead button with no message. A save that neither answered nor failed looked
 * exactly like one still in flight.
 */

export const SAVE_TIMEOUT_MS = 20000;
export const TIMED_OUT = Symbol("save-timed-out");

/**
 * Resolves to one of three words:
 *
 *   "saved"       onSave resolved true, or the wait expired and the profile the
 *                 server now holds is the member's own;
 *   "failed"      onSave rejected, resolved false, or the wait expired and the
 *                 read-back showed the values did not land;
 *   "unconfirmed" the wait expired and the read-back could not answer either
 *                 way.
 *
 * The third word exists because guessing is the defect: saying "saved" after a
 * failed write and saying "failed" after a successful one are the same lie
 * pointing in opposite directions.
 */
/**
 * @param {{
 *   onSave?: () => Promise<boolean>,
 *   verifySaved?: () => Promise<boolean>,
 *   timeoutMs?: number,
 *   setTimer?: (fn: () => void, ms: number) => unknown,
 *   clearTimer?: (id: unknown) => void,
 * }} [args]
 * @returns {Promise<"saved" | "failed" | "unconfirmed">}
 */
export async function runSave({ onSave, verifySaved, timeoutMs = SAVE_TIMEOUT_MS, setTimer, clearTimer } = {}) {
  const set = setTimer || ((fn, ms) => setTimeout(fn, ms));
  const clear = clearTimer || ((id) => clearTimeout(id));
  let timer;
  try {
    const raced = await Promise.race([
      Promise.resolve(typeof onSave === "function" ? onSave() : false),
      new Promise((resolve) => {
        timer = set(() => resolve(TIMED_OUT), timeoutMs);
      }),
    ]);
    if (raced === TIMED_OUT) {
      let landed = false;
      if (typeof verifySaved === "function") {
        try {
          landed = (await verifySaved()) === true;
        } catch {
          landed = false;
        }
      }
      return landed ? "saved" : "unconfirmed";
    }
    return raced === true ? "saved" : "failed";
  } catch {
    return "failed";
  } finally {
    if (timer !== undefined) clear(timer);
  }
}
