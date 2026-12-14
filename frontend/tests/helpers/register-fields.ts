/**
 * The register form's name and phone labels are rendered by TextField
 * (src/app/(telugu)/register/page-client.tsx:626), which appends the required marker
 * " *" or the optional marker " (ఐచ్ఛికం)" to whatever label it is handed. The accessible
 * name is therefore never the bare label, which is why these assertions were once written
 * as case-insensitive SUBSTRING matches. A substring match drifts: "full name" also appears
 * in "Son's full name" the moment a registrant is selected, and the Telugu literal the specs
 * used ("పూర్తి పేరు (Full Name)") is not the string the page renders at all.
 *
 * These anchored regexes pin the label the page actually renders, ignore the trailing
 * required/optional marker, and cannot match a different field. Both strings are copied
 * from the source above (name default at line 223, phone at line 2412), not retyped.
 */
export function registerNameField(lang: string): RegExp {
  return lang === "en" ? /^Full name/ : /^ప్రొఫైల్ వ్యక్తి పూర్తి పేరు \(Full name\)/;
}

export function registerPhoneField(lang: string): RegExp {
  return lang === "en" ? /^Mobile number \(10 digits\)/ : /^ఫోన్ నంబర్ \(10 అంకెలు\)/;
}
