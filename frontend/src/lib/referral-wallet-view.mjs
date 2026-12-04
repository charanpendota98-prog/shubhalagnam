// Step 11b-2: pure helpers for the member rewards wallet. Money arrives as
// integer paise only; anything else makes the payload invalid and the panel
// stays hidden (fail closed, never draw a guessed amount).

const isInt = (v) => typeof v === "number" && Number.isSafeInteger(v);
const isIntOrNull = (v) => v === null || v === undefined || isInt(v);
const ROW_TYPES = new Set([
  "referral_commission", "milestone_bonus", "reversal",
  "payout_reserve", "payout_success", "payout_return", "admin_adjust",
]);

/** Integer paise -> "₹1,234.50" (Indian grouping). Negative keeps its sign. */
export function formatPaise(paise) {
  if (!isInt(paise)) throw new TypeError("paise must be a safe integer");
  const neg = paise < 0;
  const abs = Math.abs(paise);
  const rupees = Math.floor(abs / 100);
  const frac = abs % 100;
  const digits = String(rupees);
  const last3 = digits.slice(-3);
  const rest = digits.slice(0, -3);
  const grouped = rest ? rest.replace(/\B(?=(\d{2})+(?!\d))/g, ",") + "," + last3 : last3;
  return (neg ? "-" : "") + "\u20b9" + grouped + (frac ? "." + String(frac).padStart(2, "0") : "");
}

/** Seconds -> "in 3 days" / "in 5 hours" / "today" (en or te). */
export function countdownLabel(seconds, te) {
  if (!isInt(seconds) || seconds < 0) return "";
  if (seconds === 0) return te ? "ఇప్పుడు అందుబాటులో" : "available now";
  const days = Math.ceil(seconds / 86400);
  if (seconds < 86400) {
    const hours = Math.max(1, Math.ceil(seconds / 3600));
    // Telugu: singular noun after a count of 1 (1 గంటలో), plural otherwise.
    return te ? `${hours} ${hours === 1 ? "గంటలో" : "గంటల్లో"}` : `in ${hours} ${hours === 1 ? "hour" : "hours"}`;
  }
  return te ? `${days} ${days === 1 ? "రోజులో" : "రోజుల్లో"}` : `in ${days} ${days === 1 ? "day" : "days"}`;
}

/** Percent (0-100, integer) of the way to the next achievement. */
export function progressPercent(paid, next) {
  if (!next) return 100;
  if (!isInt(paid) || paid < 0 || !isInt(next.n) || next.n <= 0) return 0;
  return Math.max(0, Math.min(100, Math.floor((paid * 100) / next.n)));
}

const LABELS = {
  referral_commission: ["Referral reward", "రిఫరల్ రివార్డ్"],
  milestone_bonus: ["Achievement bonus", "అచీవ్‌మెంట్ బోనస్"],
  reversal: ["Reversed (refund)", "రివర్స్ (రీఫండ్)"],
  payout_reserve: ["Withdrawal reserved", "విత్‌డ్రాకు కేటాయింపు"],
  payout_success: ["Withdrawn", "విత్‌డ్రా అయింది"],
  payout_return: ["Withdrawal returned", "విత్‌డ్రా వెనక్కి వచ్చింది"],
  admin_adjust: ["Adjustment by support", "సపోర్ట్ సర్దుబాటు"],
};
export function rowLabel(type, te) {
  const pair = LABELS[type];
  return pair ? pair[te ? 1 : 0] : "";
}

const STATES = {
  PENDING: ["Pending", "పెండింగ్"],
  AVAILABLE_WITH_HOLDBACK: ["Mostly available", "ఎక్కువ భాగం అందుబాటులో"],
  AVAILABLE: ["Available", "అందుబాటులో"],
};
export function stateLabel(state, te) {
  const pair = STATES[state];
  return pair ? pair[te ? 1 : 0] : "";
}

/**
 * Validate the rewards-wallet response. Returns the payload when every money
 * field is an integer and the shape is exactly what the UI renders, else null.
 */
export function parseRewardsWallet(json) {
  try {
    if (!json || json.success !== true || typeof json.rewards_open !== "boolean") return null;
    const w = json.wallet, p = json.progress, rows = json.statement;
    if (!w || !p || !Array.isArray(rows)) return null;
    for (const k of ["pending_paise", "available_paise", "holdback_paise", "lifetime_credited_paise"]) {
      if (!isInt(w[k])) return null;
    }
    if (w.wallet_state !== "OK" && w.wallet_state !== "BLOCKED_RECOVERY") return null;
    if (!isInt(p.paid_referrals) || p.paid_referrals < 0) return null;
    if (typeof p.badge !== "string") return null;
    const n = p.next_achievement;
    // n.n is a positive achievement threshold (5/10/15/25/40) or null; 0 and
    // negatives make nonsense progress text, so they fail closed too.
    if (n !== null && !(n && isInt(n.n) && n.n > 0 && isInt(n.amount_paise) && isInt(n.remaining) && n.remaining >= 0)) return null;
    for (const r of rows) {
      if (!r || !ROW_TYPES.has(r.type) || !isInt(r.amount_paise)) return null;
      // Every row needs its stable React key and its derived state.
      const hasId = (typeof r.id === "string" && r.id !== "") || isInt(r.id);
      if (!hasId || typeof r.state !== "string" || r.state === "") return null;
      if (!isIntOrNull(r.available_in_seconds) || !isIntOrNull(r.fully_released_in_seconds)) return null;
    }
    return json;
  } catch {
    return null;
  }
}
