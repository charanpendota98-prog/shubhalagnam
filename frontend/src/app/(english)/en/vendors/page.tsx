import DirectoryPage from "@/app/(telugu)/vendors/vendor-directory";
import {translateMetadata} from "@/lib/locale-metadata";
import {metadata as originalMetadata} from "@/app/(telugu)/vendors/page";
export const metadata=translateMetadata(originalMetadata,"/vendors","en");
export const dynamic = "force-dynamic";
export default function Page() {
  return <DirectoryPage lang="en" />;
}
