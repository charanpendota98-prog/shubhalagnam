/**
 * The sentence a member reads when a preference they set is not removing anybody.
 *
 * Two reasons, and they are two sentences because they are two different things: a field
 * no profile in the list states (the data is missing, and members filling it in fixes
 * it), and a criterion the page shows on a card without ever filtering on it (the shape
 * of the product, and nothing the member can do about it).
 *
 * The rule this notice exists for: never present an unfiltered list as filtered. A
 * member who set "Kamma only" and got the full list believes the filter worked, and no
 * amount of correctness elsewhere repairs that.
 *
 * There is deliberately no label table here. The route sends label and label_te for each
 * criterion from the same table the widening notice renders from, so a criterion added
 * there cannot arrive here as an empty sentence - which is exactly what a second list of
 * nine keys did last time.
 */

/**
 * "a", "a and b", "a, b and c" in the member's language.
 * @param {string[]} names
 * @param {boolean} te
 */
function joinNames(names, te) {
  const clean = (names || []).filter(Boolean);
  if (!clean.length) return "";
  if (clean.length === 1) return clean[0];
  const last = clean[clean.length - 1];
  const head = clean.slice(0, -1).join(", ");
  return te ? `${head} మరియు ${last}` : `${head} and ${last}`;
}

/**
 * The whole inactive notice, or "" when every choice is doing something - an empty string
 * is what keeps the line off the page.
 * @param {Array<{key?: string, label?: string, label_te?: string, reason?: string}>} rows
 * @param {boolean} te
 */
export function inactiveNotice(rows, te = false) {
  // A row with no name in the member's language is dropped rather than rendered: a
  // sentence that starts with a comma names nothing, and an unnamed criterion is worse
  // than the notice being one line shorter.
  const list = (Array.isArray(rows) ? rows : [])
    .filter((row) => row && typeof row === "object")
    .filter((row) => String((te ? row.label_te : row.label) || "").trim());
  const blank = list.filter((row) => row.reason === "field_blank");
  const shown = list.filter((row) => row.reason === "reported_only");
  const parts = [];

  if (blank.length) {
    const names = joinNames(blank.map((row) => (te ? row.label_te : row.label)), te);
    const one = blank.length === 1;
    parts.push(te
      ? `${names} ఇంకా ఎవరినీ తొలగించడం లేదు: ఇక్కడి ప్రొఫైల్స్ అవి ఇవ్వలేదు. సభ్యులు అవి నింపినప్పుడు అవి పని చేస్తాయి.`
      : `${names} ${one ? "is" : "are"} not removing anyone yet: none of the profiles here state ${one ? "it" : "them"}. `
        + `${one ? "It starts" : "They start"} working as members fill ${one ? "it" : "them"} in.`);
  }

  if (shown.length) {
    const names = joinNames(shown.map((row) => (te ? row.label_te : row.label)), te);
    const one = shown.length === 1;
    parts.push(te
      ? `${names} ప్రతి ప్రొఫైల్లో కనిపిస్తాయి, కానీ మీ జాబితా నుంచి ఎవరినీ తొలగించవు.`
      : `${names} ${one ? "is" : "are"} shown on each profile but ${one ? "does" : "do"} not remove anyone from your list.`);
  }

  return parts.join(" ");
}
