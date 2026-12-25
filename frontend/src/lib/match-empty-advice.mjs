/**
 * The sentence the empty matches page shows when it was the member's own saved choices
 * that emptied it.
 *
 * The route sends preferences.reason and, under it, closest_relaxation.advice. There is
 * no number to show: the route reaches that branch only when even every choice relaxed
 * returns nobody, so "widen this one and you will get 4" would be a promise the product
 * cannot keep. What the member can act on is the difference between "your choices are
 * the problem" and "there is nobody here yet".
 *
 * Telugu copy is written here and goes to Cherry's review batch; the two languages are
 * kept side by side so the review sees both.
 */
const COPY = {
  no_relaxation_helps: {
    en: "No member matches your saved choices yet, and widening them would not help: there is nobody to show. Clear your filters to see everyone.",
    te: "మీ ప్రాధాన్యతలకు సరిపోయే సభ్యులు ఇంకా లేరు. షరతులు సడలించినా ఫలితం ఉండదు — ఫిల్టర్లను తీసివేసి అందరినీ చూడండి.",
  },
  // Reachable only if the empty branch is entered with an empty gate list, which cannot
  // happen today: with no choice chosen nothing is excluded, so the pool is never empty
  // for this reason and a member with no saved preferences gets `no_saved_preferences`
  // and the page's own filter wording instead. It stays as a guard for a future change
  // that opens the branch, and it is not counted as member-facing copy until one does.
  no_saved_choices: {
    en: "You have not saved any choices yet, so this list is not narrowed by them. Clear your filters to see everyone.",
    te: "మీరు ఇంకా ప్రాధాన్యతలు సేవ్ చేయలేదు, కాబట్టి అవి ఈ జాబితాను తగ్గించలేదు. ఫిల్టర్లను తీసివేసి అందరినీ చూడండి.",
  },
};

/**
 * "" when the empty list was not caused by saved choices, so the page keeps its own
 * filter wording and never claims a cause it cannot know.
 * @param {object|null|undefined} prefs the response's preferences block
 * @param {boolean} te
 */
export function emptyAdvice(prefs, te = false) {
  const block = prefs && typeof prefs === "object" ? prefs : {};
  if (String(block.reason || "") !== "no_profile_inside_saved_preferences") return "";
  const advice = String((block.closest_relaxation && block.closest_relaxation.advice) || "");
  const copy = COPY[advice];
  if (!copy) return "";
  return te ? copy.te : copy.en;
}

/**
 * The criteria the member's own saved choices had in effect when the list came back
 * empty, named so the empty page can say which ones produced it. Every one of them is
 * named rather than a guessed culprit: with several gates set, any of them could be the
 * one excluding everybody, and picking one would be a confident wrong answer about the
 * member's own request.
 * @param {object|null|undefined} prefs
 * @param {boolean} te
 * @returns {Array<{key: string, label: string, action: string}>}
 */
export function emptiedByChoices(prefs, te = false) {
  const block = prefs && typeof prefs === "object" ? prefs : {};
  if (String(block.reason || "") !== "no_profile_inside_saved_preferences") return [];
  const rows = Array.isArray(block.emptied_by) ? block.emptied_by : [];
  return rows
    .filter((row) => row && typeof row === "object" && String(row.key || "").trim())
    .map((row) => {
      const label = String((te ? row.label_te : row.label) || "").trim();
      return {
        key: String(row.key),
        label,
        action: te ? `${label} సడలించండి` : `Widen ${label}`,
      };
    })
    .filter((row) => row.label);
}

/**
 * The sentence above those buttons, or "" when there is nothing to name.
 * @param {object|null|undefined} prefs
 * @param {boolean} te
 */
export function emptiedByText(prefs, te = false) {
  const choices = emptiedByChoices(prefs, te);
  if (!choices.length) return "";
  const names = choices.map((choice) => choice.label);
  const joined = names.length === 1
    ? names[0]
    : te
      ? `${names.slice(0, -1).join(", ")} మరియు ${names[names.length - 1]}`
      : `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}`;
  return te
    ? `ఈ జాబితాను ఖాళీ చేసింది మీ ఎంపికలే: ${joined}. వాటిలో ఒకటి సడలిస్తే ఎవరు ఉన్నారో కనిపిస్తారు.`
    : `Your own choices are what emptied this list: ${joined}. Widen one of them to see who is there.`;
}
