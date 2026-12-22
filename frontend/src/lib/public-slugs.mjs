/**
 * The public URL slug for a community, when it is not the channel key itself.
 *
 * The caste landing pages are addressed by the channel registry's key:
 * `/castes/reddy-bride`, `/castes/kapu-groom-hyderabad`. That is fine while the
 * key and the community's own name agree. `yadava_goud` is the one place they
 * do not: the channel is Yadava/Golla — its label is "Yadava • Golla", its
 * aliases are yadav, yadava, golla and golla(yadava), and the registry lists
 * Goud as a separate community with its own channel — but the key kept the
 * Goud half of an older combined bucket. So 100 live URLs said "Goud" in the
 * address and "Golla" in the heading, which is two different communities on the
 * same page.
 *
 * The key stays. It is the identity the backend routes on, the channel ids are
 * `c_yadava_goud_bride` / `c_yadava_goud_groom` in channels_config.py and in the
 * operator's chanmap, and member rows already carry it; renaming it is a data
 * migration, not a copy fix. Only the address changes, here.
 *
 * Two functions, one map:
 *   publicSlugFor(key)      key → the slug a page is built and linked under
 *   canonicalKeyFor(slug)   slug → the key the catalogue and the backend use
 *
 * `canonicalKeyFor` accepts BOTH the new slug and the old one. The old slug is
 * redirected in next.config.mjs before a page renders, so in a healthy deploy
 * nothing reaches it — but if a redirect is ever missed, the page still renders
 * with the new slug as its canonical rather than 404ing or declaring itself
 * canonical at an address that redirects.
 */

/** @type {Readonly<Record<string, string>>} */
export const PUBLIC_SLUGS = Object.freeze({
  yadava_goud: "yadava_golla",
});

/** @type {Readonly<Record<string, string>>} */
const KEY_BY_SLUG = Object.freeze(
  Object.fromEntries(Object.entries(PUBLIC_SLUGS).map(([key, slug]) => [slug, key])),
);

/**
 * @param {unknown} key channel registry key
 * @returns {string} the slug segment this community's pages live under
 */
export function publicSlugFor(key) {
  const value = String(key ?? "");
  return PUBLIC_SLUGS[value] || value;
}

/**
 * @param {unknown} slugKey the caste half of a slug, already joined with "_"
 * @returns {string} the registry key, or the input unchanged when it is not a renamed slug
 */
export function canonicalKeyFor(slugKey) {
  const value = String(slugKey ?? "");
  return KEY_BY_SLUG[value] || value;
}

/**
 * Every rename, for the redirect rules and the tests that hold them together.
 * @returns {{ key: string, from: string, to: string }[]}
 */
export function renamedSlugs() {
  return Object.entries(PUBLIC_SLUGS).map(([key, slug]) => ({ key, from: key, to: slug }));
}
