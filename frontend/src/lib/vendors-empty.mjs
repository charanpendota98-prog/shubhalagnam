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
 * so "we could not check" is never rendered as "there are none". A backend that never
 * answers is that same failure, on a deadline (lib/server-read.mjs), not an open socket.
 */
import { serverRead } from "./server-read.mjs";

export async function loadVendorsEmpty(base = process.env.BACKEND_URL || "http://localhost:8000") {
  try {
    const res = await serverRead(`${base}/api/vendors?limit=12`);
    if (!res.ok) return null;
    const data = await res.json();
    if (!Array.isArray(data?.vendors)) return null;
    return data.vendors.length === 0;
  } catch {
    return null;
  }
}
