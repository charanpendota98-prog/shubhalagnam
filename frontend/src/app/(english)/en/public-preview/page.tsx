import Page from "@/app/(telugu)/public-preview/page";
import {translateMetadata} from "@/lib/locale-metadata";
import {metadata as originalMetadata} from "@/app/(telugu)/public-preview/page";
export const metadata=translateMetadata(originalMetadata,"/public-preview","en");
export default Page;
