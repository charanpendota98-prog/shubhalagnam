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
  const rawName = String(p.full_name || "").trim();
  const rawAge = String(p.age ?? "").trim();
  return {
    // The API's historical empty-name marker is not a person's name.
    fullName: rawName === "—" ? "" : rawName,
    gender: p.gender || "Bride",
    // A loaded profile contributes age only. Exact DOB is a separate per-viewer
    // birth-details grant and is not consent to print it in a shareable biodata.
    // The editor's manual DOB field remains available for the person preparing it.
    age: /^\d{1,3}$/.test(rawAge) ? rawAge : "",
    dob: "",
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
