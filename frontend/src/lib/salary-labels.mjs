/**
 * Salary filter labels, in one place.
 *
 * A minimum is a floor ("₹5 లక్షలు+"): everything at or above that amount. A
 * maximum is a ceiling ("₹5 లక్షలు వరకు"): everything up to it. The applied
 * filter chips and the select options both read from here, so one value can
 * never be shown as a band in one control and a bound in the other, or in one
 * word order in the chip and the opposite order in the select.
 */
export function salaryAmountLabel(amount, te) {
  if (!(amount > 0)) return te ? "ఏదైనా" : "Any";
  const lakhs = amount / 100_000;
  if (lakhs >= 100) {
    const crores = lakhs / 100;
    const formatted = Number.isInteger(crores) ? String(crores) : crores.toFixed(1);
    if (te) return `₹${formatted} ${crores === 1 ? "కోటి" : "కోట్లు"}`;
    return `₹${formatted} ${crores === 1 ? "Crore" : "Crores"}`;
  }
  const formatted = Number.isInteger(lakhs) ? String(lakhs) : lakhs.toFixed(1);
  if (te) return `₹${formatted} ${lakhs === 1 ? "లక్ష" : "లక్షలు"}`;
  return `₹${formatted} ${lakhs === 1 ? "Lakh" : "Lakhs"}`;
}

/** A minimum: the amount and everything above it. */
export function salaryFloorLabel(amount, te) {
  if (!(amount > 0)) return te ? "ఏదైనా" : "Any";
  return `${salaryAmountLabel(amount, te)}+`;
}

/** A maximum: everything up to the amount. */
export function salaryCeilingLabel(amount, te) {
  if (!(amount > 0)) return te ? "ఏదైనా" : "Any";
  return te ? `${salaryAmountLabel(amount, te)} వరకు` : `Up to ${salaryAmountLabel(amount, te)}`;
}
