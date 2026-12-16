import Page from "@/app/(telugu)/vendors/page";
import {translateMetadata} from "@/lib/locale-metadata";
import {generateMetadata as originalMetadata} from "@/app/(telugu)/vendors/page";

/* The hub's robots and copy are decided per request from the same public
 * listing count the Telugu route reads, so this locale cannot be baked at build
 * time with the other locale's answer. */
export const dynamic = "force-dynamic";

export async function generateMetadata() {
  return translateMetadata(await originalMetadata(),"/vendors","en");
}
export default Page;
