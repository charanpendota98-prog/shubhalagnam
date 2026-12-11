/**
 * Plan codes (S_99, S_199, S_299, S_499, BUREAU_999, BUREAU_2999) are internal
 * identifiers used by the API and the payment flow. Member-facing copy shows a
 * plan name instead, and never prints the code itself.
 *
 * These names are the same ones the paid plan cards render, so a bucket or a
 * payout row reads like the plan the member actually bought.
 */
const PLAN_NAMES: Record<string, { en: string; te: string }> = {
  FREE: { en: "Free", te: "ఉచితం" },
  S_99: { en: "Sambandham", te: "సంబంధం" },
  S_199: { en: "Family", te: "ఫ్యామిలీ" },
  S_299: { en: "Premium", te: "ప్రీమియం" },
  S_499: { en: "VIP", te: "వీఐపీ" },
  BUREAU_999: { en: "Bureau Starter", te: "బ్యూరో స్టార్టర్" },
  BUREAU_2999: { en: "Bureau Pro", te: "బ్యూరో ప్రో" },
};

const BUCKET_KINDS: Record<string, { en: string; te: string }> = {
  paid_plan: { en: "Paid", te: "చెల్లింపు" },
  bonus_or_free: { en: "Bonus / Free", te: "బోనస్ / ఉచితం" },
  legacy_or_free: { en: "Free / Legacy", te: "ఉచిత/పాతవి" },
  refund: { en: "Refunded", te: "వాపసు" },
};

/** Neutral label used when a record carries a code no plan maps to. */
const NEUTRAL = { en: "Plan credits", te: "ప్లాన్ క్రెడిట్స్" };

export function bucketKindLabel(kind: unknown, te: boolean): string {
  const key = String(kind ?? "").trim().toLowerCase();
  const named = BUCKET_KINDS[key];
  if (named) return te ? named.te : named.en;
  return te ? "క్రెడిట్స్" : "Credits";
}

export function planDisplayName(code: unknown, te: boolean): string {
  const key = String(code ?? "").trim().toUpperCase();
  const named = PLAN_NAMES[key];
  const pick = named || NEUTRAL;
  return te ? pick.te : pick.en;
}
