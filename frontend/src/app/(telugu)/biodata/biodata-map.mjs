/**
 * The fields a loaded profile contributes to a printed biodata.
 *
 * This exists as its own module so the mapping can be tested without a browser.
 * It was extracted from the auto-fill in biodata-client.tsx after a printed
 * document turned out to drop every field the mapper did not name: father,
 * mother, siblings and the member's own native place were collected by the
 * site, accepted by the profile whitelist, and then never reached the page.
 */
export function biodataProfileFields(profile, stateLabel) {
  const p = profile || {};
  return {
    fullName: p.full_name || "",
    gender: p.gender || "Bride",
    dob: p.dob || "",
    height: p.height || "",
    caste: p.caste || "",
    subCaste: p.sub_caste || "",
    gothram: p.gothram || "",
    star: p.star || "",
    rasi: p.rasi || "",
    education: p.education || "",
    educationDetail: p.education_detail || "",
    job: p.job || "",
    company: p.company || "",
    salary: p.salary || "",
    workLocation: p.work_location || [p.district, stateLabel].filter(Boolean).join(", "),
    // The member's own answer first; district and state are only the fallback for
    // a profile that has never been asked. Before this, a member who typed their
    // native place got their district printed instead.
    nativePlace: p.native_place || [p.district, stateLabel].filter(Boolean).join(", "),
    // Collected on /me, accepted by the profile whitelist, and dropped here until
    // now: the printed page showed empty markers where the family belongs.
    fatherName: p.father_name || "",
    fatherOccupation: p.father_occupation || "",
    motherName: p.mother_name || "",
    motherOccupation: p.mother_occupation || "",
    // Printed on the document and never storable until now: the store had no key.
    properties: p.properties || "",
    contactPerson: p.contact_person || "",
    address: p.address || "",
    houseName: p.house_name || "",
    diet: p.diet || "",
    // Asked for by the document panel and stored nowhere: a Muslim member's firqa and
    // jamat and a Christian member's church were typed, printed and lost.
    islamicSect: p.islamic_sect || "",
    islamicJamath: p.islamic_jamath || "",
    namazStatus: p.namaz_status || "",
    christianDenomination: p.christian_denomination || "",
    churchName: p.church_name || "",
    siblings: [p.brothers, p.sisters]
      .map((value) => String(value ?? "").trim())
      .filter(Boolean)
      .join(" · "),
    photoUrl: p.photo_url || "",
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
