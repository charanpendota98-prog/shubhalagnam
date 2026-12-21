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
import type {Page} from "@playwright/test";

export function registerNameField(lang: string): RegExp {
  return lang === "en" ? /^Full name/ : /^పూర్తి పేరు/;
}

export function registerPhoneField(lang: string): RegExp {
  return lang === "en" ? /^Mobile number \(10 digits\)/ : /^ఫోన్ నంబర్ \(10 అంకెలు\)/;
}

/**
 * The five fields the review gate requires, which the quick form now asks for.
 *
 * Registration specs that submit the quick form have to answer them or the submit
 * never leaves the browser: the form refuses with the gate's own list instead of
 * posting. They are answered by id rather than by label so this does not depend on
 * copy, and the two selects are chosen by index because their option lists are long
 * and their order is not this helper's subject.
 */
export async function fillGateFields(page: Page, lang: string): Promise<void> {
  const about = lang === "te"
    ? "సిన్తెటిక్ పరీక్ష కోసం మాత్రమే రాసిన పరిచయం, చదవడానికి వాక్యంగా ఉండేలా తగినంత పొడవుగా."
    : "Synthetic about text, written only for this test, long enough to read as a sentence or two.";
  const expectations = lang === "te"
    ? "సిన్తెటిక్ పరీక్ష కోసం మాత్రమే రాసిన అంచనాలు, భాగస్వామి ఎలా ఉండాలో వివరిస్తూ."
    : "Synthetic expectation text, written only for this test, describing the partner being looked for.";
  await page.locator("#quick-height").selectOption({index: 3});
  await page.locator("#quick-marital").selectOption("Pelli Kaledu");
  await page.locator("#quick-family-type").selectOption({index: 1});
  await page.locator("#quick-about").fill(about);
  await page.locator("#quick-expectations").fill(expectations);
}

/**
 * Email is required at registration since it became the only free recovery channel.
 *
 * These specs stub the API, so the address never leaves the browser; one fixed
 * synthetic address keeps the failure messages readable when a spec forgets to call
 * this, which is the point of filling it in a helper rather than in five specs.
 */
export const SYNTHETIC_REGISTER_EMAIL = "synthetic.registration@example.invalid";

export async function fillRecoveryEmail(page: Page): Promise<void> {
  await page.locator('input[type="email"]').first().fill(SYNTHETIC_REGISTER_EMAIL);
}
