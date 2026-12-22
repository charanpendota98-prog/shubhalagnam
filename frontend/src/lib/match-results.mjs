import { DISTRICT_TELUGU, MARITAL_STATUS_FILTER_OPTIONS, stateFullName } from "./telugu-data.ts";
/**
 * Merge offset-based search pages without rendering duplicate member cards if
 * new profiles shift the API's sort order between requests.
 * @param {Array<Record<string, unknown>>} current
 * @param {Array<Record<string, unknown>>} incoming
 * @returns {Array<Record<string, unknown>>}
 */
export function mergeMatchPages(current, incoming) {
  const seen = new Set(current.map((row) => String(row.tsap_id || row.id || "").trim()).filter(Boolean));
  const merged = [...current];
  for (const row of incoming) {
    const id = String(row.tsap_id || row.id || "").trim();
    if (id && seen.has(id)) continue;
    if (id) seen.add(id);
    merged.push(row);
  }
  return merged;
}

/**
 * The signed-out envelope /api/search already returns: `signin_required: true` with
 * `results` holding public teaser rows. The page used to discard it and show a sign-in
 * gate, so "visitors see real profiles" was built on the server and never rendered.
 *
 * This returns ONLY the fields a teaser card may show. The allowlist is deliberate: the
 * server already refuses to publish identity fields to a signed-out caller, and a card
 * that copied the whole row would undo that the day the payload grows a field.
 *
 * @param {unknown} value the parsed /api/search response
 * @returns {{count: number, cards: Array<Record<string, unknown>>}}
 */
const TEASER_FIELDS = [
  "profile_for", "gender", "age", "marital_status", "district", "state",
  "has_photo", "has_voice", "boosted",
];

export function teaserCardsFrom(value) {
  if (!value || typeof value !== "object") return { count: 0, cards: [] };
  const envelope = /** @type {Record<string, unknown>} */ (value);
  if (envelope.signin_required !== true) return { count: 0, cards: [] };
  const rows = Array.isArray(envelope.results) ? envelope.results : [];
  const cards = [];
  for (const row of rows) {
    if (!row || typeof row !== "object") continue;
    const card = {};
    for (const field of TEASER_FIELDS) {
      const fieldValue = /** @type {Record<string, unknown>} */ (row)[field];
      card[field] = fieldValue === undefined ? null : fieldValue;
    }
    // A card prints an age or prints nothing. "—" is the placeholder the server uses for
    // an absent value, and printing it as an age would read as a fact about a person.
    card.age = typeof card.age === "number" && Number.isFinite(card.age) && card.age > 0 ? card.age : null;
    cards.push(card);
  }
  const total = envelope.total;
  const count = typeof total === "number" && Number.isFinite(total) && total >= 0 ? total : cards.length;
  return { count, cards };
}

// One vocabulary for the card: the site's own marital list, its district map and its
// state names. The card is shown to people who are not members yet, so a label that
// exists only on the signed-in card is a label this one would have to invent.
const MARITAL_TE = Object.fromEntries(MARITAL_STATUS_FILTER_OPTIONS.map((o) => [o.value.toLowerCase(), o.te]));
const MARITAL_EN = Object.fromEntries(MARITAL_STATUS_FILTER_OPTIONS.map((o) => [o.value.toLowerCase(), o.en]));

/**
 * The words a teaser card shows, in one language, composed from the site's own maps.
 *
 * The test beside this asserts that the Telugu output carries no Latin letters and the
 * English output carries no Telugu script. That catches the class this card got wrong
 * twice (an English marital label, then an English district on the Telugu page), and it
 * will catch the next field somebody adds to the payload.
 *
 * IT DOES NOT CHECK MEANING. A wrong Telugu word in telugu-data.ts passes, because the
 * assertion is about script. The widowed forms come from that file and still want a
 * native reader's eye.
 *
 * @param {Record<string, unknown>} card one teaser row
 * @param {"te"|"en"} lang
 * @returns {{headline: string, subline: string, notes: string[]}}
 */
export function teaserCardLines(card, lang = "te") {
  const te = lang === "te";
  const row = card && typeof card === "object" ? card : {};
  const gender = String(row.gender || "").trim().toLowerCase();
  const genderLabel = gender === "groom" ? (te ? "వరుడు" : "Groom") : (te ? "వధువు" : "Bride");
  const age = typeof row.age === "number" && Number.isFinite(row.age) && row.age > 0 ? row.age : null;
  const headline = age ? `${genderLabel} · ${age}` : genderLabel;

  const marital = maritalLabel(row.marital_status, gender, te);
  const districtRaw = String(row.district || "").trim();
  const district = te ? (DISTRICT_TELUGU[districtRaw] || districtRaw) : districtRaw;
  // stateFullName defaults to Telangana when it is given nothing, which is right for a
  // form and wrong for a card: a member who listed no state must not be placed in one.
  const stateRaw = String(row.state || "").trim();
  const state = stateRaw ? stateFullName(stateRaw, te) : "";
  const place = [district, state].filter(Boolean).join(", ");
  const subline = [marital, place].filter(Boolean).join(" · ");

  const notes = [];
  if (row.boosted) notes.push(te ? "స్పాన్సర్డ్ ప్లేస్‌మెంట్" : "Sponsored placement");
  if (row.has_photo) notes.push(te ? "ఫోటో లాగిన్ తర్వాత" : "Photo after sign-in");
  if (row.has_voice) notes.push(te ? "వాయిస్ నోట్ లాగిన్ తర్వాత" : "Voice note after sign-in");
  return { headline, subline, notes };
}

function maritalLabel(value, gender, te) {
  const raw = String(value || "").trim().toLowerCase();
  if (!raw) return "";
  const canonical =
    ["never married", "single", "pelli kaledu"].includes(raw) ? "pelli kaledu"
    : ["divorced", "vidakuulu"].includes(raw) ? "divorced"
    : ["separated"].includes(raw) ? "separated"
    : ["awaiting divorce", "divorce pending"].includes(raw) ? "awaiting divorce"
    : raw === "widowed" ? (gender === "groom" ? "widower" : "widow")
    : ["widow", "widower"].includes(raw) ? raw
    : "";
  const table = te ? MARITAL_TE : MARITAL_EN;
  return table[canonical] || String(value || "").trim();
}
