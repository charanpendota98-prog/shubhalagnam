import Home from "@/app/(telugu)/home-client";
import { loadVendorsEmpty } from "@/lib/vendors-empty.mjs";
import {localeMetadata} from "@/lib/locale-metadata";
export const metadata=localeMetadata("/","en");
// Same section, same honest empty state, same reason: it has to be in the bytes.
export default async function Page() {
  const initialVendorsEmpty = await loadVendorsEmpty();
  return <Home initialVendorsEmpty={initialVendorsEmpty} />;
}
