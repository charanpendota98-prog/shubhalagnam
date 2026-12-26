/**
 * The fields a loaded profile contributes to a printed biodata.
 *
 * This exists as its own module so the mapping can be tested without a browser.
 * It was extracted from the auto-fill in biodata-client.tsx after a printed
 * document turned out to drop every field the mapper did not name: father,
 * mother, siblings and the member's own native place were collected by the
 * site, accepted by the profile whitelist, and then never reached the page.
 */
const text = (value) => {
  const result = String(value ?? "").trim();
  return result === "—" ? "" : result;
};

export function biodataProfileFields(profile, stateLabel) {
  const p = profile || {};
  return {
    fullName: text(p.full_name),
    gender: text(p.gender) || "Bride",
    // Cherry decided another member's DOB stays behind the per-viewer birth-detail
    // gate. A permitted profile payload supplies age, not DOB; never infer one here.
    dob: text(p.dob),
    age: text(p.age),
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
