/**
 * How many vendor listings the directory actually has, or 0 when that cannot be
 * read. The public endpoint already applies the rule - backend/main.py serves
 * /api/vendors with include_inactive=False and backend/vendors.py filters through
 * is_active_listing - so this counts exactly the set a visitor can see.
 *
 * Fails closed on every path: no BACKEND_URL, a non-ok response, an unreadable
 * body, a throw, or 800ms without an answer all return 0. A guessed count is the
 * same class of claim as an invented lastmod, and the direction it fails in has to
 * be the one that promises less.
 */
export async function vendorListingCount(): Promise<number> {
  const backend = process.env.BACKEND_URL;
  if (!backend) return 0;
  try {
    const r = await fetch(`${backend}/api/vendors`, { cache: "no-store", signal: AbortSignal.timeout(800) });
    if (!r.ok) return 0;
    const d = await r.json();
    if (Array.isArray(d?.vendors)) return d.vendors.length;
    const total = Number(d?.total);
    return Number.isFinite(total) ? total : 0;
  } catch {
    return 0;
  }
}
