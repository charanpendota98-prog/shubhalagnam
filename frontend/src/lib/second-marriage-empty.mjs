/**
 * Whether the site currently has no published second-marriage profiles - resolved on the server.
 *
 * The page's own empty state carries the trust statement: "నమూనా లేదా కల్పిత ప్రొఫైళ్లు చూపించం.
 * తర్వాత మళ్లీ చూడండి." / "We do not substitute sample profiles. Please check again later." That
 * sentence is the claim that separates this site from one that fakes profiles, and on live
 * ba9a4b5e it was not in the served bytes at all: the page fetched profiles in the browser, so a
 * crawler and a no-JS visitor never saw it, and the HTML said nothing either way.
 *
 * Returns true only when a read SUCCEEDED and found zero profiles. A failed read returns null,
 * because "we could not check" must never be dressed up as "there are none" - the page already
 * has a separate state for that.
 *
 * Revalidated rather than no-store: this runs once per render of a public page, and the answer
 * changes when a profile is published, not per visitor. The read carries a deadline
 * (lib/server-read.mjs): a backend that never answers is the "could not check" state, not a
 * render that waits on the socket.
 */
import { serverRead } from "./server-read.mjs";

export async function loadSecondMarriageEmpty(base = process.env.BACKEND_URL || "http://localhost:8000") {
  try {
    const res = await serverRead(`${base}/api/search?second_marriage=true&limit=60`);
    if (!res.ok) return null;
    const data = await res.json();
    if (!Array.isArray(data?.results)) return null;
    return data.results.length === 0;
  } catch {
    return null;
  }
}
