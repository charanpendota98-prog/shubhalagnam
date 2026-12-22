/**
 * The public complaint form's rules, kept out of the component so they can be
 * tested without a browser.
 *
 * Everything here mirrors what the backend enforces (PUBLIC_COMPLAINT_* in
 * backend/ecosystem3.py). The form checks first so a person is told what is wrong
 * before a round trip, and the server checks again because a form is not a gate.
 */

export type ComplaintCategory =
  | "account_access"
  | "billing"
  | "verification"
  | "privacy_dpdp"
  | "safety_appeal"
  | "technical"
  | "general";

export type ComplaintDraft = {
  category: ComplaintCategory;
  subject: string;
  message: string;
  contact: string;
  profileReference: string;
  website: string;
};

export type ComplaintBody = {
  category: ComplaintCategory;
  subject: string;
  message: string;
  contact: string;
  profile_reference: string;
  website: string;
};

export const MIN_SUBJECT = 4;
export const MIN_MESSAGE = 10;
export const MAX_SUBJECT = 120;
export const MAX_MESSAGE = 2000;
export const MAX_CONTACT = 120;
export const MAX_PROFILE_REFERENCE = 40;

export const COMPLAINT_CATEGORIES: { value: ComplaintCategory; te: string; en: string }[] = [
  { value: "account_access", te: "ఖాతా లేదా login", en: "Account or login" },
  { value: "billing", te: "చెల్లింపు, రీఫండ్", en: "Payment or refund" },
  { value: "verification", te: "వెరిఫికేషన్", en: "Verification" },
  { value: "privacy_dpdp", te: "గోప్యత లేదా నా డేటా", en: "Privacy or my data" },
  { value: "safety_appeal", te: "భద్రత లేదా బ్యాన్", en: "Safety or a ban" },
  { value: "technical", te: "సైట్ పనిచేయడం లేదు", en: "The site is not working" },
  { value: "general", te: "వేరే విషయం", en: "Something else" },
];

export const EMPTY_DRAFT: ComplaintDraft = {
  category: "account_access",
  subject: "",
  message: "",
  contact: "",
  profileReference: "",
  website: "",
};

/** Trim to the shape the server accepts, and refuse locally what it would refuse. */
export function buildComplaintBody(draft: ComplaintDraft): { ok: boolean; error: "subject" | "message" | null; body: ComplaintBody } {
  const subject = String(draft.subject || "").trim().slice(0, MAX_SUBJECT);
  const message = String(draft.message || "").trim().slice(0, MAX_MESSAGE);
  const body: ComplaintBody = {
    category: draft.category,
    subject,
    message,
    contact: String(draft.contact || "").trim().slice(0, MAX_CONTACT),
    profile_reference: String(draft.profileReference || "").trim().slice(0, MAX_PROFILE_REFERENCE),
    // Sent so the server can tell a person from a bot. Never shown, never required.
    website: String(draft.website || "").trim(),
  };
  if (subject.length < MIN_SUBJECT) return { ok: false, error: "subject", body };
  if (message.length < MIN_MESSAGE) return { ok: false, error: "message", body };
  return { ok: true, error: null, body };
}

/**
 * The reference the server issued, or "" when the response is not one we can
 * trust. A screen that shows "sent" without a reference is the failure this whole
 * route exists to stop, so an unreadable body is an error, not a success.
 */
export function complaintReference(value: unknown): string {
  if (!value || typeof value !== "object" || Array.isArray(value)) return "";
  const data = value as Record<string, unknown>;
  if (data.success !== true) return "";
  const reference = typeof data.reference === "string" ? data.reference.trim() : "";
  return /^[A-Z]{2,4}-\d{6}-[A-Z0-9]{4,8}$/.test(reference) ? reference : "";
}

/** The sentence the server wrote, in the reader's language, or "" when it wrote none. */
export function complaintMessage(value: unknown, telugu: boolean): string {
  if (!value || typeof value !== "object" || Array.isArray(value)) return "";
  const message = (value as Record<string, unknown>).message;
  if (!message || typeof message !== "object" || Array.isArray(message)) return "";
  const row = message as Record<string, unknown>;
  const text = telugu ? row.te : row.en;
  return typeof text === "string" ? text.trim() : "";
}
