/**
 * The one-day share kit's price, resolved on the server.
 *
 * The footer link used to read the price in a client fetch, so the served HTML
 * carried the short label ("వ్యాపారులకు ప్రచార కిట్" / "Vendor promo kits") and
 * the price appeared only after hydration. That made the same footer link read
 * two different ways on the same site: a no-JS visitor and a crawler saw one
 * label, a member with a fast phone saw another, and a slow phone saw both in
 * turn. A price is a load-bearing fact; it belongs in the bytes.
 *
 * The number still comes from the packages payload rather than being typed in
 * here, so it follows the catalogue when a price moves. A failed or empty read
 * returns null and the footer shows the label without a price, which is the
 * honest state, not a guess.
 *
 * Revalidated rather than no-store: this runs in the root layout of every page,
 * and a per-request backend call on every route would be a cost with no benefit.
 * The read carries a deadline (lib/server-read.mjs) so a backend that never answers
 * costs the footer its price, not the page its render.
 */
import { serverRead } from "./server-read.mjs";

export async function loadShareKitPrice(base = process.env.BACKEND_URL || "http://localhost:8000") {
  try {
    const res = await serverRead(`${base}/api/vendors/packages`);
    if (!res.ok) return null;
    const data = await res.json();
    const kit = (data?.packages || []).find((p) => p?.code === "V_SINGLE_POST");
    const price = Number(kit?.price);
    return Number.isFinite(price) && price > 0 ? price : null;
  } catch {
    return null;
  }
}
