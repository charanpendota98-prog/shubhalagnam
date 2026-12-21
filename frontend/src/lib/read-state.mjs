/**
 * The degraded-read marker.
 *
 * A failed read and a real empty answer are different facts, and until now several
 * surfaces rendered them as the same nothing: the community count said "not available"
 * in one sentence while an empty community said "no profiles yet", but nothing in the
 * HTML distinguished them, so every check we own treated a broken backend and an empty
 * directory as the same page.
 *
 * The rule this file encodes:
 *   - a real empty answer renders with NO marker at all;
 *   - a failed read renders with data-read-state="degraded" and the surface it belongs to.
 *
 * That asymmetry is deliberate. A marker that appeared on both states would reproduce the
 * defect in a new form, and a test could not tell them apart. The absence of the marker is
 * what says "this page is telling you the truth about an empty directory".
 *
 * The helpers are pure so the distinction can be tested without rendering a page.
 */

/** The only value data-read-state takes. Kept exported so callers cannot invent variants. */
export const READ_STATE_DEGRADED = "degraded";

/**
 * Attributes for a container that is rendering a degraded state.
 * Spread into JSX: {...readStateAttrs("community-count")}.
 */
export function readStateAttrs(surface) {
  return {
    "data-read-state": READ_STATE_DEGRADED,
    "data-read-surface": String(surface || "unknown"),
  };
}

/**
 * Three states for a read that can fail, empty, or answer:
 *   null            -> "degraded"  (we could not read it; say so, never "none")
 *   {total: 0}      -> "empty"     (a real zero, no marker)
 *   {total: n > 0}  -> "ok"
 * Anything malformed is treated as degraded rather than empty, because a shape we do not
 * understand is not evidence that the directory is empty.
 */
export function snapshotState(snapshot) {
  if (snapshot === null || snapshot === undefined) return "degraded";
  const total = Number(snapshot.total);
  if (!Number.isFinite(total) || total < 0) return "degraded";
  return total > 0 ? "ok" : "empty";
}

/**
 * The vendor section's first paint. The server answers whether the directory has any
 * listings: true means a confirmed empty directory, false means it has some, null means
 * the read failed. null is the only one that is degraded.
 */
export function vendorsEmptyState(initialEmpty) {
  if (initialEmpty === true) return "empty";
  if (initialEmpty === false) return "ok";
  return "degraded";
}

/** Marker attributes for a state, empty object for anything that is not degraded. */
export function stateAttrs(state, surface) {
  return state === READ_STATE_DEGRADED ? readStateAttrs(surface) : {};
}
