// Step 11b-3 (plan v2.3 §17.5/§17.6): member share-prompt policy.
// Pure decisions over a tiny localStorage record; the component owns the IO.
//
// Rules:
//  * at most one prompt per browser session;
//  * a dismiss or a completed share snoozes the prompt for 14 days;
//  * the third dismissal retires the prompt forever;
//  * the server's share_prompts_allowed (budget auto-hide / kill switch)
//    always wins;
//  * share text a member sends to friends carries NO rupee amounts and no
//    reward figures - reward rules live in the programme terms only.
//
// Every decision fails closed: corrupt or surprising state means "hide".

export const SNOOZE_DAYS = 14;
export const MAX_DISMISSALS = 3;
export const STORAGE_KEY = "mv_share_prompt_v1";
export const SESSION_KEY = "mv_share_prompt_shown";

const DAY_MS = 86400 * 1000;
const MONEY = /₹|\bRs\b\.?|\brupees?\b|रूपा|రూపాయ/i;

/** Money-wording guard applied to every string the prompt can emit. */
export function hasMoneyWording(text) {
  return MONEY.test(String(text ?? ""));
}

/** Parse the stored record; anything unparseable fails closed (null). */
export function readState(storage) {
  try {
    const raw = storage.getItem(STORAGE_KEY);
    if (raw === null) return { dismissals: 0, snoozedUntil: 0, retired: false };
    const s = JSON.parse(raw);
    if (!s || typeof s !== "object") return null;
    const dismissals = s.dismissals, snoozedUntil = s.snoozedUntil, retired = s.retired;
    if (!Number.isSafeInteger(dismissals) || dismissals < 0) return null;
    if (!Number.isSafeInteger(snoozedUntil) || snoozedUntil < 0) return null;
    if (typeof retired !== "boolean") return null;
    return { dismissals, snoozedUntil, retired };
  } catch {
    return null;
  }
}

/** "show" or "hide". Any doubt hides. */
export function decideSharePrompt({ now, state, sessionShown, serverAllowed, shareCode }) {
  if (serverAllowed !== true) return "hide";
  if (!shareCode || typeof shareCode !== "string") return "hide";
  if (sessionShown) return "hide";
  if (!state) return "hide";
  if (state.retired || state.dismissals >= MAX_DISMISSALS) return "hide";
  if (state.snoozedUntil && now < state.snoozedUntil) return "hide";
  return "show";
}

/**
 * Once-per-session slot. Returns "taken" (already shown this session),
 * "claimed" (flag durably recorded, safe to show) or "unavailable"
 * (storage throws or does not hold the flag: fail closed, never show).
 */
export function claimSessionSlot(storage) {
  try {
    if (storage.getItem(SESSION_KEY) === "1") return "taken";
    storage.setItem(SESSION_KEY, "1");
    return storage.getItem(SESSION_KEY) === "1" ? "claimed" : "unavailable";
  } catch {
    return "unavailable";
  }
}

/** Dismiss: 14-day snooze; the third dismissal retires the prompt. */
export function dismissState(state, now) {
  const dismissals = state.dismissals + 1;
  return {
    dismissals,
    snoozedUntil: now + SNOOZE_DAYS * DAY_MS,
    retired: dismissals >= MAX_DISMISSALS,
  };
}

/** Completed share: 14-day snooze, never a retirement. */
export function sharedState(state, now) {
  return { dismissals: state.dismissals, snoozedUntil: now + SNOOZE_DAYS * DAY_MS, retired: state.retired };
}

export function writeState(storage, state) {
  try {
    storage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch { /* storage full / private mode: the next visit just re-decides */ }
}

/** The message a member sends to a friend. No amounts, terms linked. */
export function shareText(te, code, link) {
  const linkLine = link ? (te ? `\nనా referral link: ${link}` : `\nMy referral link: ${link}`) : "";
  const text = te
    ? `మన వివాహ (Mana Vivaha) - తెలుగు వివాహ వేదిక.\nఉచిత రిజిస్ట్రేషన్ • 3 ఆసక్తి రిక్వెస్ట్‌లు.${linkLine}\nనిబంధనలు: https://manavivaha.in/referral`
    : `Mana Vivaha - Telugu matrimony.\nFree registration • 3 interest requests.${linkLine}\nTerms: https://manavivaha.in/referral`;
  return hasMoneyWording(text) ? "" : text;
}

/** Share targets carry the click-source marker the landing page reads. */
export function shareLinks(te, code) {
  const base = `https://manavivaha.in/r/${encodeURIComponent(code)}`;
  const waText = shareText(te, code, `${base}?c=whatsapp`);
  const tgText = shareText(te, code, "");   // the url param already carries the link
  if (!waText || !tgText) return null;
  return {
    whatsapp: `https://wa.me/?text=${encodeURIComponent(waText)}`,
    telegram: `https://t.me/share/url?url=${encodeURIComponent(`${base}?c=telegram`)}&text=${encodeURIComponent(tgText)}`,
  };
}
