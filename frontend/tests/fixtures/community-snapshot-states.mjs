/**
 * Which community-snapshot state a caste hub renders, decided once so the
 * verifier and the spec that asserts the page cannot disagree.
 *
 * WHY THIS EXISTS
 * The hub's "what is here right now" card has four states, and three of them are
 * decided by what the snapshot endpoint answers: a count, zero, and a withheld
 * count (which reaches the page as null and renders the fallback). The verifier
 * already answers /internal/community-snapshot with three members, so the counted
 * state is covered - locale-restricted.spec.ts asserts that sentence on four hub
 * routes. What no check could render was the ZERO state, which is the sentence a
 * real visitor sees on a community with no approved profile, and the WITHHELD
 * state, where the page must say the count is unavailable rather than borrow a
 * number.
 *
 * WHY AN EXPLICIT MAP AND NOT A HASH
 * Every community not named here keeps the verifier's existing three-member
 * answer, because that is the positive control locale-restricted.spec.ts relies
 * on. A hash would move Reddy into a variant and take that control down with it,
 * silently. The two variants are named communities, and the spec fails loudly if
 * the site no longer has them rather than skipping past a fixture that stopped
 * covering a state.
 */

/** Community names exactly as `caste.name` reaches the hub page, and their state. */
export const SNAPSHOT_VARIANTS = [
  { prefix: "Kamma", state: "zero" },
  { prefix: "Kapu", state: "withheld" },
];

/** The state for one community name. Anything not named above keeps the count. */
export function variantForCaste(name) {
  const text = String(name || "").trim();
  for (const variant of SNAPSHOT_VARIANTS) {
    if (text === variant.prefix) {
      return variant.state;
    }
  }
  return "counted";
}
