/**
 * The one place that decides what a community page is supposed to be.
 *
 * The served-bytes guard used to work out whether a page was empty by matching the
 * sentence the page prints. That coupled the guard to copy it does not own: the day the
 * empty sentence was rewritten with a call to action, every page stopped matching, the
 * empty sample silently became zero, and the guard failed on a step nobody had run
 * before. The guard was right to fail - it had lost its control case - but the coupling
 * was the defect.
 *
 * So the expectation lives here, next to the stub that produces the data, and the guard
 * asks this module what each page should be instead of reading the page's prose. Copy can
 * change freely; this file and the stub move together.
 *
 * THREE STATES, matching src/lib/caste-indexability.ts:
 *   listed  - the community has approved profiles: indexed, and in the sitemap.
 *   empty   - the community has none: noindex + follow + self-canonical, and NOT in the
 *             sitemap.
 *   unknown - the backend could not answer: the page says the count is unavailable and asks
 *             NOT to be indexed, the same as an empty one. An unread count is not evidence of
 *             a listing. This direction reversed on 2026-12-25: the old rule kept unknown
 *             indexed so an outage could not hide the set, and the result was that the only
 *             community page Google could index was indexable for exactly that reason while
 *             serving "the current count is not available" to whoever it sent.
 */

/** The community the stub gives a listing, so the listed direction always has a sample. */
export const LISTED = { caste: "Reddy", role: "groom" };

/** The community the stub refuses to answer for, so the unknown direction has a sample. */
export const UNKNOWN = { caste: "Kamma", role: "bride" };

/* The two pages that must always be probed, even if the sitemap or the hub fails to link
   them. Discovery can lose a page; the control cases cannot depend on discovery. */
export const LISTED_PATH = "/castes/reddy-groom";
export const UNKNOWN_PATH = "/castes/kamma-bride";

/* The loader sends gender as "Bride" / "Groom" and the caste display name as a word like
   "Reddy". Comparing those literally is how this fixture first went wrong: the stub matched
   nothing, every community came back empty, and the guard reported the listed and unknown
   directions as missing samples. Normalise both sides. */
const genderWord = (value) => {
  const v = String(value || "").trim().toLowerCase();
  if (v === "groom" || v === "bride") return v;
  return v;
};
const casteWord = (value) => String(value || "").trim().toLowerCase().split(/[^a-z]+/).filter(Boolean)[0] || "";

const slugify = (value) => String(value || "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");

/**
 * What the stub answers for a community. The stub serves this; the guard expects this.
 * Every community that is not LISTED or UNKNOWN is empty by construction, so the empty
 * direction can never lose its sample either.
 */
export function snapshotFor({ caste, gender, district }) {
  const isListed = casteWord(caste) === casteWord(LISTED.caste) && genderWord(gender) === LISTED.role && !district;
  if (isListed) {
    return {
      status: 200,
      body: {
        total: 1,
        counts_published: true,
        preview: [
          {
            age: 30,
            marital_status: "Never Married",
            district: "Hyderabad",
            state: "Telangana",
            has_photo: false,
            selfie_verified: false,
            id_verified: false,
          },
        ],
      },
    };
  }
  const isUnknown = casteWord(caste) === casteWord(UNKNOWN.caste) && genderWord(gender) === UNKNOWN.role && !district;
  if (isUnknown) return { status: 503, body: { detail: "fixture: the snapshot backend is unavailable" } };
  return { status: 200, body: { total: 0, counts_published: true, preview: [] } };
}

/** listed | empty | unknown, from the slug alone, using the same shape the app parses. */
export function expectedForSlug(slug) {
  const parts = String(slug || "").toLowerCase().replace(/^\/?(en\/)?castes\//, "").split("-").filter(Boolean);
  const roleIdx = parts.findIndex((p) => p === "bride" || p === "groom");
  if (roleIdx <= 0) return "empty";
  const casteSlug = parts.slice(0, roleIdx).join("-");
  const role = parts[roleIdx];
  const district = parts.slice(roleIdx + 1).join("-");
  if (slugify(LISTED.caste) === casteSlug && LISTED.role === role && !district) return "listed";
  if (slugify(UNKNOWN.caste) === casteSlug && UNKNOWN.role === role && !district) return "unknown";
  return "empty";
}

/**
 * The decision, kept pure so it can be red-proved without a server. It reads the response's
 * facts and never the page's prose.
 */
export function decide(expectation, facts) {
  const { status, noindex, follow, canonical, inSitemap } = facts;
  if (status !== 200) return { ok: false, failure: `status ${status}, expected 200` };

  if (expectation === "empty") {
    if (inSitemap) return { ok: false, failure: "an empty community page is listed in the sitemap" };
    if (!noindex) return { ok: false, failure: "empty, but asks to be indexed (no noindex)" };
    if (!follow) return { ok: false, failure: "noindex without follow - the links out of it stop counting" };
    if (!canonical) return { ok: false, failure: "no self-canonical on an empty page" };
    return { ok: true };
  }

  if (expectation === "listed") {
    if (!inSitemap) return { ok: false, failure: "has listings but is missing from the sitemap" };
    if (noindex) return { ok: false, failure: "has listings but serves noindex" };
    return { ok: true };
  }

  if (expectation === "unknown") {
    if (!noindex) return { ok: false, failure: "the count could not be read and the page asks to be indexed - an unread count is not evidence of a listing" };
    if (!follow) return { ok: false, failure: "noindex without follow - the links out of an unknown page stop counting" };
    if (!canonical) return { ok: false, failure: "no self-canonical on a page whose count could not be read" };
    return { ok: true };
  }

  return { ok: false, failure: `unknown expectation ${JSON.stringify(expectation)}` };
}
