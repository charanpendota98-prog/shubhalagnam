/**
 * Which page owns the help entry point.
 *
 * The home search card carries its own help link, and the floating launcher has
 * to stand down there: measured on the live page, a form field sits under that
 * corner at most scroll positions, so a launcher that hides when it would cover
 * a field is hidden for nearly the whole page.
 *
 * The card mounts later than the launcher, so this is a module-level flag the
 * launcher reads at mount, plus an event for the case where the card mounts
 * after the launcher is already listening.
 */
let inlineHelp = false;

export function markInlineHelp() {
  inlineHelp = true;
  if (typeof window !== "undefined") window.dispatchEvent(new Event("tsap:support-inline"));
}

export function hasInlineHelp() {
  return inlineHelp;
}
