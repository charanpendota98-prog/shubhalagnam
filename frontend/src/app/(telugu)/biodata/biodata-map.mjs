/**
 * The fields a loaded profile contributes to a printed biodata.
 *
 * This exists as its own module so the mapping can be tested without a browser.
 * It was extracted from the auto-fill in biodata-client.tsx after a printed
 * document turned out to drop every field the mapper did not name: father,
 * mother, siblings and the member's own native place were collected by the
 * site, accepted by the profile whitelist, and then never reached the page.
 */

/**
 * What the profile API writes where a member has no value: an em dash.
 *
 * `interest.safe_user` fills full_name, gender, caste, education, job, salary, height,
 * marital_status and district with this dash when the record holds nothing, and the
 * dash is a rendering choice made for the card and the profile page, which both print
 * it as-is. It is not a value. A legacy record with no stored name therefore arrives
 * with a name of "—", which is a non-empty string, so the document's name gate saw a
 * name and the file downloaded as "—_ManaVivaha_Biodata.jpg".
 *
 * The gate cannot catch a payload that lies about emptiness, and the payload cannot be
 * changed to "" without emptying every card that prints a dash today, so the marker is
 * read here - once, for every field - and mapped to empty. The document renders an
 * empty slot as the same dash through fixedField, so nothing changes on the page; what
 * changes is that an absent value stops being mistaken for data.
 */
export const API_EMPTY_FIELD = "—";

/** One profile field as the document should hold it: the API's marker reads as empty. */
export function biodataFieldText(value) {
  const text = String(value ?? "").trim();
  return text === API_EMPTY_FIELD ? "" : text;
}

export function biodataProfileFields(profile, stateLabel) {
  const p = profile || {};
  const text = biodataFieldText;
  return {
    fullName: text(p.full_name),
    gender: text(p.gender) || "Bride",
    dob: text(p.dob),
    height: text(p.height),
    caste: text(p.caste),
    subCaste: text(p.sub_caste),
    gothram: text(p.gothram),
    star: text(p.star),
    rasi: text(p.rasi),
    education: text(p.education),
    educationDetail: text(p.education_detail),
    job: text(p.job),
    company: text(p.company),
    salary: text(p.salary),
    workLocation: text(p.work_location) || [text(p.district), text(stateLabel)].filter(Boolean).join(", "),
    // The member's own answer first; district and state are only the fallback for
    // a profile that has never been asked. Before this, a member who typed their
    // native place got their district printed instead.
    nativePlace: text(p.native_place) || [text(p.district), text(stateLabel)].filter(Boolean).join(", "),
    // Collected on /me, accepted by the profile whitelist, and dropped here until
    // now: the printed page showed empty markers where the family belongs.
    fatherName: text(p.father_name),
    fatherOccupation: text(p.father_occupation),
    motherName: text(p.mother_name),
    motherOccupation: text(p.mother_occupation),
    // Printed on the document and never storable until now: the store had no key.
    properties: text(p.properties),
    contactPerson: text(p.contact_person),
    address: text(p.address),
    houseName: text(p.house_name),
    diet: text(p.diet),
    // Asked for by the document panel and stored nowhere: a Muslim member's firqa and
    // jamat and a Christian member's church were typed, printed and lost.
    islamicSect: text(p.islamic_sect),
    islamicJamath: text(p.islamic_jamath),
    namazStatus: text(p.namaz_status),
    christianDenomination: text(p.christian_denomination),
    churchName: text(p.church_name),
    siblings: [p.brothers, p.sisters]
      .map((value) => text(value))
      .filter(Boolean)
      .join(" · "),
    photoUrl: text(p.photo_url),
  };
}

/**
 * The download's file name, built from the name rather than from the gate.
 *
 * A name that is empty, or only spaces, produced "_ManaVivaha_Biodata.jpg" - a leading
 * underscore that travels with the file into whatever the family forwards. Trim,
 * collapse whitespace, drop the characters a file name cannot carry, and fall back to
 * the plain product name when nothing is left. The gate refuses an empty name before
 * this runs, and this stays correct anyway: a gate and a file-name builder are two
 * places, and one of them will drift.
 */
export function biodataFileName(fullName) {
  const base = String(fullName ?? "").trim().replace(/\s+/g, "_").replace(/[\\/:*?"<>|]+/g, "");
  return base ? `${base}_ManaVivaha_Biodata.jpg` : "ManaVivaha_Biodata.jpg";
}
