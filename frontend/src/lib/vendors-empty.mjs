/**
 * Whether the vendor directory has any listings - resolved on the server.
 *
 * The home page's vendor section carries an honest empty state ("ఇంకా ఎలాంటి జాబితా లేదు" /
 * "No vendor listings yet") and the promise that nothing is fabricated to fill it. On live
 * ba9a4b5e that state was not in the served bytes at all: the section fetched vendors in the
 * browser, so a crawler and a no-JS visitor saw a section that said nothing - neither a listing
 * nor the statement that there are none yet.
 *
 * Returns true only when a read SUCCEEDED and found zero vendors. A failed read returns null,
 * so "we could not check" is never rendered as "there are none".
 */
export async function loadVendorsEmpty(base = process.env.BACKEND_URL || "http://localhost:8000") {
  try {
    const res = await fetch(`${base}/api/vendors?limit=12`, { next: { revalidate: 300 } });
    if (!res.ok) return null;
    const data = await res.json();
    if (!Array.isArray(data?.vendors)) return null;
    return data.vendors.length === 0;
  } catch {
    return null;
  }
}

/**
 * Whether the site may promote the directory in the nav and footer.
 *
 * Only a CONFIRMED listing turns it on: the API answered and returned at least one
 * vendor. A failed read (null) keeps the link off, because "we could not check" is
 * not evidence that there is something to send a couple to. The link comes back by
 * itself on the first live listing, with no manual flag to remember.
 */
export function vendorsDirectoryLinkable(empty) {
  return empty === false;
}

/**
 * Drop the directory entry from a menu or footer list unless a listing is live.
 *
 * Kept as a pure function so both directions are exercised by a test rather than
 * asserted from source: the same list, with `listed` true, must still carry the entry.
 */
export function vendorNavItems(items, listed) {
  return listed ? items : items.filter((item) => item.href !== "/vendors");
}
