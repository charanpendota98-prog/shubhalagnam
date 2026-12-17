import DirectoryPage from "@/app/(telugu)/bureau/directory";
import {translateMetadata} from "@/lib/locale-metadata";
import {metadata as originalMetadata} from "@/app/(telugu)/bureau/page";
export const metadata=translateMetadata(originalMetadata,"/bureau","en");
export default function Page() {
  return <DirectoryPage lang="en" />;
}
