/**
 * What a signed-out visitor is told about how many profiles match (MT-08,
 * decided 2026-12-16).
 *
 * The threshold is five, and it lives here as one constant with its reason beside
 * it, so the number can be argued with later instead of being found by reading
 * code. Below it the page shows a count-free phrase rather than the number: a
 * count of exactly one on a narrow filter tells a visitor that a particular
 * person is on the site, which is the same information the profile page spends
 * its effort protecting. The phrase for every count below five is the same
 * string, so one match and three matches cannot be told apart from the page.
 */
export const PUBLIC_COUNT_THRESHOLD = 5;

/**
 * Has the visitor changed anything away from the page's defaults?
 *
 * The count line has to know this, because "37 profiles match these filters" is a
 * false sentence on a first load, when the visitor has applied no filter at all:
 * the page's own defaults (age 18 to 60, everything else empty) are not a filter
 * the visitor chose. Comparing against DEFAULT_MATCH_FILTERS is the only way to
 * tell a chosen filter from a default one, since both arrive as ordinary values.
 */
export function hasActiveFilters(filters) {
  for (const [key, value] of Object.entries(DEFAULT_MATCH_FILTERS)) {
    const current = filters?.[key];
    if (typeof value === "boolean") {
      if (Boolean(current) !== value) return true;
    } else if (typeof value === "number") {
      if (Number(current ?? value) !== value) return true;
    } else if (String(current ?? "").trim() !== String(value).trim()) {
      return true;
    }
  }
  return false;
}

/**
 * The line for a known count. Null means the count is unknown: render nothing.
 *
 * `filtered` says whether the visitor has applied a filter. With none applied the
 * sentence names the site, not a filter nobody set: the same number, said truly.
 */
export function publicCountLine(count, te, filtered = true) {
  // A missing answer is not zero. Number(null) is 0, so the null check has to come
  // before the conversion, or a backend that never answered would be reported to
  // the visitor as "no profiles match these filters" - a claim the page cannot make.
  if (count === null || count === undefined) return null;
  const n = Number(count);
  if (!Number.isFinite(n) || n < 0) return null;
  if (!filtered) {
    if (n === 0) return te ? "సైట్‌లో ఇంకా ప్రొఫైల్స్ ఏవీ లేవు" : "No profiles are listed on the site yet";
    if (n < PUBLIC_COUNT_THRESHOLD) return te ? "కొన్ని ప్రొఫైల్స్ సైట్‌లో ఉన్నాయి" : "Some profiles are on the site";
    return te ? `${n} ప్రొఫైల్స్ సైట్‌లో ఉన్నాయి` : `${n} profiles are on the site`;
  }
  if (n === 0) {
    return te ? "ఈ ఫిల్టర్లకు సరిపోయే ప్రొఫైల్స్ ఇంకా లేవు" : "No profiles match these filters yet";
  }
  if (n < PUBLIC_COUNT_THRESHOLD) {
    return te ? "కొన్ని ప్రొఫైల్స్ సరిపోతున్నాయి" : "Some profiles match your filters";
  }
  return te
    ? `${n} ప్రొఫైల్స్ ఈ ఫిల్టర్లకు సరిపోతున్నాయి`
    : `${n} profiles match these filters`;
}

/** The one action the count line offers, in both languages. */
export function publicCountCta(te) {
  return te ? "ఉచితంగా రిజిస్టర్ చేసుకోండి" : "Register free";
}

/**
 * The filters a public count may be asked about: the page's own filter model,
 * minus the ones that only a member's view uses (sort, paging, "already seen",
 * "already interested"). The backend rejects an unknown filter with 400 rather
 * than ignoring it, so this list has to be a subset of its
 * _MATCH_COUNT_FILTERS; a guard test reads that list out of backend/main.py and
 * fails if this one grows past it.
 */
import { DEFAULT_MATCH_FILTERS } from "./match-filter-query.mjs";

export const PUBLIC_COUNT_FILTER_KEYS = [
  "gender", "q", "caste", "sub_caste", "district", "state", "job", "education",
  "salary_min", "salary_max", "marital_status", "children", "religion",
  "age_min", "age_max", "star", "rasi", "dosham", "verified_only", "photo_only",
  "nri_only", "height_min", "height_max", "mother_tongue", "country", "city",
  "verification_level", "family_type", "diet", "min_completeness",
  "skip_same_gothram", "second_marriage",
];

/**
 * The query string for a count of the given filters. Empty, null, false and zero
 * values are dropped exactly as the member's own search drops them, so the count
 * is of the same set the results area would list.
 */
export function matchCountQuery(filters) {
  const q = new URLSearchParams();
  for (const key of PUBLIC_COUNT_FILTER_KEYS) {
    const value = filters?.[key];
    if (value === "" || value === null || value === undefined || value === false || value === 0) continue;
    q.set(key, String(value));
  }
  return q.toString();
}
