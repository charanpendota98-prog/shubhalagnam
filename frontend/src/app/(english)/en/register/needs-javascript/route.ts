import {registrationRefusalPage} from "@/lib/registration-refusal";

/** The English twin of /register/needs-javascript. See that route for why it exists. */
export const dynamic = "force-dynamic";

export function POST() {
  return registrationRefusalPage("en");
}

export function GET() {
  return registrationRefusalPage("en");
}
