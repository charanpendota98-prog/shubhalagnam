/**
 * The report categories the safety form offers.
 *
 * These are a fixed list. The backend validates against the same seven keys in
 * backend/safety.py REPORT_CATEGORIES, and a report with any other key is rejected there,
 * so the chooser must offer exactly these and nothing invented.
 *
 * They used to arrive only from /api/safety/tips at render time. When that read failed - or
 * when the page was built while the backend was unreachable - the <select> shipped with zero
 * options: measured on the live release dd05420d, /safety's served HTML contained the chooser
 * and 0 <option> elements. A member who opened the report form could not say what happened, on
 * a healthy backend, because the list depended on a network call that had already failed once.
 *
 * A fixed list does not need a network call to exist. The read still supplies the tips, and if
 * it ever carries categories they are used in preference, so a category added on the backend
 * still appears without a frontend deploy; but the form never renders empty.
 *
 * Keep in step with backend/safety.py REPORT_CATEGORIES. scripts/safety-categories-static.test.mjs
 * fails if the keys drift, which is what stops the two lists separating.
 */

export const SAFETY_REPORT_CATEGORIES = [
  { key: "fake_profile", en: "Fake profile", te: "నకిలీ ప్రొఫైల్", severity: "high",
    desc: "ఫోటో/పేరు/వివరాలు నిజం కాదు (ఫోటోలు వేరే వాళ్లవి)" },
  { key: "advance_money", en: "Advance-money request", te: "ముందు డబ్బు అడిగారు", severity: "high",
    desc: "Advance/registration/visa కోసం డబ్బు అడిగారు లేదా ఒత్తిడి చేశారు" },
  { key: "harassment", en: "Harassment or abusive language", te: "వేధింపు / అసభ్య మాటలు", severity: "high",
    desc: "అసభ్యంగా మాట్లాడారు, బెదిరించారు, బ్లాక్‌మెయిల్ చేశారు" },
  { key: "wrong_photo", en: "Incorrect photo", te: "ఫోటో మార్చేశారు", severity: "medium",
    desc: "ఫోటో వేరు, అసలు వ్యక్తి వేరు (వీడియో కాల్‌లో తెలిసింది)" },
  { key: "already_married", en: "Married status not disclosed", te: "ఇప్పటికే పెళ్లి అయ్యింది", severity: "high",
    desc: "పెళ్లి అయింది కానీ ప్రొఫైల్‌లో లేదు అని చెప్పలేదు" },
  { key: "spam", en: "Spam or advertising", te: "స్పామ్ / ప్రకటనలు", severity: "low",
    desc: "ఆసక్తి కాదు — వ్యాపార లేదా ప్రకటన సందేశాలు పంపిస్తున్నారు" },
  { key: "other", en: "Other", te: "ఇతర", severity: "medium", desc: "వేరే సమస్య — వివరాలు రాయండి" },
];

/** The payload's list when it actually carries one, the fixed list otherwise. */
export function reportCategoriesOrFallback(fromPayload) {
  const list = Array.isArray(fromPayload) ? fromPayload.filter((c) => c && typeof c === "object" && c.key) : [];
  return list.length ? list : SAFETY_REPORT_CATEGORIES;
}
