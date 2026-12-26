/**
 * When does the account page ask a member to add an email?
 *
 * The rule lives here, as a plain module, because it is the part worth testing. A member with
 * no verified address cannot recover a forgotten password on their own - recovery needs an
 * address to send a code to - and until 26 Dec the product never asked anyone to add one. The
 * only way to become unrecoverable was to never be asked.
 *
 * The prompt is a mitigation, not a cure: adding an address needs the password, so a member
 * who has already forgotten it cannot use this prompt either. What it buys is that a member
 * who still remembers the password is told, once, while they can still act.
 *
 * Shape, so it cannot become a nag: /me only, dismissible, seven days before it returns, and
 * never for a member who has a verified address.
 */

const DAY_MS = 24 * 60 * 60 * 1000;

/** Seven days, the dismissal window. */
export const RECOVERY_PROMPT_DISMISS_MS = 7 * DAY_MS;

/** True only when there is no address at all, or the stored one was never verified. */
export function needsRecoveryEmail(profile) {
  if (!profile || typeof profile !== "object") return false;
  const email = typeof profile.email === "string" ? profile.email.trim() : "";
  if (!email) return true;
  return profile.email_verified !== true;
}

/** The dismissal key is per member, so one member's "later" is not another's. */
export function recoveryPromptKey(tsapId) {
  return `recovery-email-prompt-dismissed-until:${String(tsapId || "").toUpperCase()}`;
}

/** The instant a dismissal made at `now` expires. */
export function recoveryPromptDismissUntil(now) {
  return Number(now) + RECOVERY_PROMPT_DISMISS_MS;
}

/**
 * The whole decision, in one place: show only for a member who needs an address, and only
 * when there is no live dismissal. A missing, unreadable or past dismissal means show.
 */
export function shouldShowRecoveryPrompt(profile, dismissedUntil, now) {
  if (!needsRecoveryEmail(profile)) return false;
  const until = Number(dismissedUntil);
  if (!Number.isFinite(until)) return true;
  return !(until > Number(now));
}
