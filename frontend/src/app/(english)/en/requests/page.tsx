// The account shell must not be prerendered. A prerendered /me or /requests is one
// build-time copy of a per-member page: it is served from the shared cache to every
// visitor, signed in or not, and it is the copy that carries no member state at all.
export const dynamic = "force-dynamic";

import Page from "@/app/(telugu)/requests/page";
import {translateMetadata} from "@/lib/locale-metadata";
import {metadata as originalMetadata} from "@/app/(telugu)/requests/page";
export const metadata=translateMetadata(originalMetadata,"/requests","en");
export default Page;
