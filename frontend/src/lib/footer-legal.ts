/**
 * The lines the footer's legal block shows, as data.
 *
 * Consumer Protection (E-Commerce) Rules 2020, r.4(2) and r.4(4), ask a site
 * that sells online to publish the entity, where it is, and a route for
 * complaints. Those values are owner-supplied deployment configuration, so the
 * block renders what exists and nothing else: an unset legal name is a gap to
 * fill, not a line to invent. Kept out of the component so both directions -
 * every value present, and none - can be asserted without a browser.
 */
export type LegalSource = {
  legalName?: string;
  location?: string;
  grievanceOfficer?: string;
  contactNumber?: string;
};

export type LegalLine = { key: "legalName" | "location" | "grievanceOfficer" | "contactNumber"; en: string; te: string; value: string };

const LABELS: Record<LegalLine["key"], { en: string; te: string }> = {
  legalName: { en: "Legal name", te: "చట్టపరమైన పేరు" },
  location: { en: "Address", te: "చిరునామా" },
  grievanceOfficer: { en: "Grievance officer", te: "ఫిర్యాదు అధికారి" },
  contactNumber: { en: "Phone", te: "ఫోన్" },
};

/** One line per value that is actually set, in a fixed order. */
export function legalFooterLines(src: LegalSource): LegalLine[] {
  const order: LegalLine["key"][] = ["legalName", "location", "grievanceOfficer", "contactNumber"];
  return order
    .map((key) => {
      const value = String(src[key] ?? "").trim();
      return value ? { key, en: LABELS[key].en, te: LABELS[key].te, value } : null;
    })
    .filter((line): line is LegalLine => line !== null);
}
