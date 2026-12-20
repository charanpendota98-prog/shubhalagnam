import { parseSlug } from "./seo-pages";

/**
 * Whether a path is a community route whose slug the catalogue does not have.
 *
 * This is the ONE place the answer is decided, and it decides it with parseSlug - the
 * same function the page uses to parse the slug and the catalogue uses to build it. The
 * proxy answers 404 from this, so a rule re-implemented beside it (its own regex, its own
 * idea of a valid caste) cannot drift into disagreeing with the page: there is nothing to
 * drift from.
 *
 * Two segments or more (/castes/p/2) is pagination and never matches.
 */
const CASTE_PATH = /^\/(?:en\/)?castes\/([^/]+)\/?$/;

export function casteRouteMissing(pathname: string): boolean {
  const match = String(pathname || "").match(CASTE_PATH);
  if (!match) return false;
  let slug = match[1];
  try {
    slug = decodeURIComponent(slug);
  } catch {
    /* a malformed escape is not a community page either */
    return true;
  }
  return !parseSlug(slug);
}
