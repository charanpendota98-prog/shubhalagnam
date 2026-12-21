/**
 * Display names are not shortened from a single full-name string.
 *
 * There used to be a firstName() here that returned the first whitespace token, on the assumption
 * that a name is given-name-first. On a Telugu family-name-first name that assumption produced a
 * profile titled with the surname and no given name - REVULURI for REVULURI SINDHU ROOPA - and it
 * was never a privacy win either, because the profile route's own <title> and Open Graph tags
 * already carry the full name. It was deleted deliberately, not lost: every display site now shows
 * the full name and lets CSS truncate it. Do not reintroduce token-based shortening.
 */

/** Paid/admin context: "Lakshmi R." */
export function shortName(fullName?: string): string {
  const parts = String(fullName || "").trim().split(/\s+/).filter(Boolean);
  if (!parts.length) return "—";
  if (parts.length === 1) return parts[0];
  return `${parts[0]} ${parts[parts.length - 1].charAt(0)}.`;
}
