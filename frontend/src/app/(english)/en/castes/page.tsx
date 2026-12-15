import DirectoryPage from "@/app/(telugu)/castes/directory";
import {translateMetadata} from "@/lib/locale-metadata";
import {metadata as originalMetadata} from "@/app/(telugu)/castes/page";
export const metadata=translateMetadata(originalMetadata,"/castes","en");
export default function Page() {
  return <DirectoryPage lang="en" />;
}
