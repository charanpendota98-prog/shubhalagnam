/**
 * Package perk text for the vendor pages.
 *
 * The perk list is authored in English in the backend and shipped with a
 * Telugu twin (`perks_te`, index-aligned, built by telugu_perks() there).
 * A perk that has no translation yet must still render, in English, rather
 * than leave a blank bullet, so the fallback lives here in one named place
 * instead of an inline `||` at each call site.
 */
export type PerkSource = { perks?: string[]; perks_te?: string[] };

export function perkText(pkg: PerkSource, index: number, te: boolean): string {
  const english = pkg.perks?.[index] ?? "";
  if (!te) return english;
  const telugu = pkg.perks_te?.[index];
  return telugu && telugu.trim() ? telugu : english;
}

/**
 * A perk line can state a limit rather than a benefit ("no reach guarantee",
 * "no identity verification", "no group posting"). Those must not be drawn with
 * the same tick as the benefits, or they read as things the package includes.
 */
export function isLimitation(text: string): boolean {
  const s = (text || "").toLowerCase();
  return /(^|[\s(])(no|not|never)\b/.test(s) || /లేదు|కాదు/.test(text || "");
}

export function packagePerks(pkg: PerkSource, te: boolean): string[] {
  return (pkg.perks ?? []).map((_, index) => perkText(pkg, index, te)).filter(Boolean);
}
