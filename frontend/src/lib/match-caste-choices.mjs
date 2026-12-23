/**
 * The community checklist on the matches page.
 *
 * It used to be CASTES, which telugu-data derives from CASTES_DETAILED - the Hindu
 * detailed catalogue, 61 names. Registration offers 88 communities across Hindu,
 * Muslim and Christian, so 21 of them could be registered and then never selected in
 * search: a member who registered as Sheikh, Pathan or Converted Christian existed in
 * the product and could not find themselves in it.
 *
 * Default to every community a member can register as. Narrow only when they have
 * already chosen a religion, because a default must never hide a community.
 */
export function casteChoices(communities, religion) {
  const wanted = String(religion || "").trim().toLowerCase();
  const seen = new Set();
  const out = [];
  for (const community of communities) {
    if (!community || !community.en) continue;
    if (wanted && String(community.religion || "").toLowerCase() !== wanted) continue;
    if (seen.has(community.en)) continue;
    seen.add(community.en);
    out.push(community.en);
  }
  return out;
}
