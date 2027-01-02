/**
 * The site's mother-tongue options, in one place.
 *
 * The same seven languages and Telugu labels already appear in the matches filter
 * (src/app/(telugu)/matches/page-client.tsx), where they were written for the search
 * side. Registration asks the same question, so it reads the same list rather than
 * carrying a second copy that can drift: a list that exists twice is a list that loses
 * a language quietly, which is the defect this field is being added to fix.
 *
 * A member's tongue may be none of these - Lambadi, Konkani, Tulu, Saurashtra - so the
 * form offers "Other" and the backend already accepts free text to 60 characters.
 */
export const MOTHER_TONGUE_OPTIONS: ReadonlyArray<{ value: string; te: string }> = [
  { value: "Telugu", te: "తెలుగు" },
  { value: "Kannada", te: "కన్నడ" },
  { value: "Tamil", te: "తమిళం" },
  { value: "Hindi", te: "హిందీ" },
  { value: "Urdu", te: "ఉర్దూ" },
  { value: "Malayalam", te: "మలయాళం" },
  { value: "English", te: "ఇంగ్లిష్" },
];
