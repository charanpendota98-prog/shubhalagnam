/**
 * The bracket rule for list values, in one place. Two rules, both deliberate.
 *
 * 1. A value carries the English name in brackets only on the Telugu page, and
 *    only when the value has no Telugu name. A translated value stands alone.
 * 2. Never print a bracket whose text is identical to the text beside it. That
 *    is not the suppression rule 1 forbids: rule 1 stops a wrong value being
 *    hidden, while this removes a pure repetition, "Other (Other)".
 *
 * A later reader must not loosen either rule to make a bracket appear. If a
 * value needs both names, it needs a Telugu name in the data, not a bracket.
 */
export function englishBracket(displayed, raw, te, hasTeluguName) {
  if (!te) return "";
  if (hasTeluguName) return "";
  if (!raw) return "";
  if (String(raw) === String(displayed)) return "";
  return `(${raw})`;
}
