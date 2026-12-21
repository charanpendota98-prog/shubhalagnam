import DirectoryPage from "@/app/(telugu)/vendors/vendor-directory";
import {vendorsMetadata} from "@/app/(telugu)/vendors/page";
export const generateMetadata = () => vendorsMetadata("en");
export const dynamic = "force-dynamic";
export default function Page() {
  return <DirectoryPage lang="en" />;
}
