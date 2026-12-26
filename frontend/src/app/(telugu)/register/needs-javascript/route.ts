import {registrationRefusalPage} from "@/lib/registration-refusal";

/**
 * Where the registration form's POST lands when the browser sent it natively.
 *
 * A member only reaches this page if the form was submitted before React mounted and
 * the inline guard that runs before any bundle did not run at all - so the account was
 * not created and nothing typed here was saved. That is the honest answer to give,
 * instead of the reload of /register that used to arrive with every field gone and no
 * explanation. POST only in spirit and in practice: the body is ignored, never parsed
 * and never stored, so no member's answers are read from it.
 */
export const dynamic = "force-dynamic";

export function POST() {
  return registrationRefusalPage("te");
}

export function GET() {
  return registrationRefusalPage("te");
}
