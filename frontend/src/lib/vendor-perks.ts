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

export function packagePerks(pkg: PerkSource, te: boolean): string[] {
  return (pkg.perks ?? []).map((_, index) => perkText(pkg, index, te)).filter(Boolean);
}
