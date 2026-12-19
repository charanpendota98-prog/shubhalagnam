// The grants screen shows one member's own grants and log, so it must never be
// prerendered. Same rule as /me.
export const dynamic = "force-dynamic";

import Page from "@/app/(telugu)/me/privacy/page";
import {translateMetadata} from "@/lib/locale-metadata";
import {metadata as originalMetadata} from "@/app/(telugu)/me/privacy/page";
export const metadata = translateMetadata(originalMetadata, "/me/privacy", "en");
export default Page;
