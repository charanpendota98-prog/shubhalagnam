/** Published CMS titles can already include a brand in either language. */
export function cmsTitleHasBrand(title: string): boolean {
  return /(?<![\p{L}\p{N}])(?:mana\s*vivaha|మన\s*వివాహ)(?![\p{L}\p{N}])/iu.test(title);
}

export function formatCmsTitle(title: string, lang: "te" | "en"): string {
  if (cmsTitleHasBrand(title)) return title;
  const suffix = lang === "te" ? "మన వివాహ (Mana Vivaha)" : "Mana Vivaha (మన వివాహ)";
  return `${title} | ${suffix}`;
}
