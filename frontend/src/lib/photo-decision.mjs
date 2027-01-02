/**
 * What a member is told about a staff decision on their photo.
 *
 * Staff write the decision in the photo review route (backend/main.py): photo_status plus
 * photo_reason and photo_reason_te, and the review sends nothing to the member. Until this
 * module the only screen that read those fields back was the photo card inside the edit tab
 * of the member's own profile, so a member whose photo had been rejected was waiting on an
 * answer they had already been given.
 *
 * Two rules live here rather than at each call site, so every surface that shows a decision
 * shows the same thing:
 *
 * 1. A Telugu reader is answered from photo_reason_te, the field staff write in Telugu. A
 *    missing Telugu note is not filled with the English one: answering a Telugu reader in
 *    English is the same defect as not answering. The decision itself is still shown.
 * 2. A note that reads like an instruction to a colleague is never quoted to the member.
 *    The console's picker only offers member-facing reasons, but the review route also
 *    takes free text from an API client, and a note written for staff ("check her ID, call
 *    before approving") must not be handed to the member as though it were addressed to
 *    them. When a note is withheld the member still sees the decision and its date.
 */

/** Statuses a decision can leave behind; anything else means no photo decision yet. */
const DECIDED_STATES = ["pending", "approved", "rejected"];

/**
 * Phrases that mean the note is talking to staff. Member-facing copy is written to "you",
 * in second person, so third person about the member is itself a signal. Being withheld is
 * the safe direction: the member loses a sentence, not a decision.
 */
const STAFF_INSTRUCTION_MARKERS = [
  /\bstaff\b/, /\badmin\b/, /\breviewer\b/, /\binternal\b/,
  /\bdo not\b/, /\bdon'?t\b/, /\bnotify\b/, /\bescalate\b/, /\bfollow[- ]up\b/,
  /\bcall (her|him|them|the member|the number)\b/, /\bwhatsapp\b/,
  /\bverify with\b/, /\bcheck with\b/, /\bask (her|him|them)\b/,
  /\bnote:/, /\btodo\b/, /\bkyc\b/, /\baadhaar\b/, /\baadhar\b/, /\btsap\b/,
  /\bsecond opinion\b/, /\bmark (her|him|them)\b/,
  /\b(she|he|her|his)\b/,
  // Telugu: staff, admin, note, and imperatives addressed to a colleague; she/he about her.
  /సిబ్బంది/, /అడ్మిన్/, /నోట్/, /తనిఖీ చేయండి/, /కాల్ చేయండి/, /సంప్రదించండి/,
  /ఆమె/, /అతను/, /అతని/,
];

/**
 * Does this note read as something written to a colleague rather than to the member?
 * True means: do not quote it.
 */
export function readsAsStaffInstruction(note) {
  const value = typeof note === "string" ? note.trim() : "";
  if (!value) return false;
  const lower = value.toLowerCase();
  if (STAFF_INSTRUCTION_MARKERS.some((marker) => marker.test(lower))) return true;
  // Working material: an address, a link, another member's ID, a phone number.
  if (/@/.test(value)) return true;
  if (/(https?:\/\/|www\.)/i.test(value)) return true;
  if (/\bMV\d{3,}\b/i.test(value)) return true;
  if (/\d{10,}/.test(value.replace(/[\s()+-]/g, ""))) return true;
  return false;
}

/** The state the member's own page gates on. Unknown or absent reads as "none". */
export function photoDecisionState(profile) {
  const status = String(profile?.photo_status ?? "").trim().toLowerCase();
  return DECIDED_STATES.includes(status) ? status : "none";
}

function memberFacingNote(value) {
  const note = typeof value === "string" ? value.trim() : "";
  if (!note) return "";
  return readsAsStaffInstruction(note) ? "" : note;
}

/**
 * The decision a member's own account page can show.
 *
 * state:   "none" | "pending" | "approved" | "rejected"
 * noteEn:  the English note, "" when there is none fit for the member to read
 * noteTe:  the Telugu note, "" when there is none fit for the member to read
 * at:      when the decision was made, "" on records decided before it was recorded
 *
 * Only a rejection carries a note: an approval or a pending review has nothing the member
 * has to read or act on, and inventing a sentence for those states would be new copy about
 * a decision nobody has made yet.
 */
export function memberPhotoDecision(profile) {
  const state = photoDecisionState(profile);
  const at = typeof profile?.photo_reviewed_at === "string" ? profile.photo_reviewed_at.trim() : "";
  if (state !== "rejected") return { state, noteEn: "", noteTe: "", at: "" };
  return {
    state,
    noteEn: memberFacingNote(profile?.photo_reason),
    noteTe: memberFacingNote(profile?.photo_reason_te),
    at,
  };
}
