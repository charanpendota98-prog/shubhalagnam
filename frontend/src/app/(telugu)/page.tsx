import Home from "./home-client";
import { loadVendorsEmpty } from "@/lib/vendors-empty.mjs";
import {localeMetadata} from "@/lib/locale-metadata";
export const metadata=localeMetadata("/","te");
// The vendor section has an honest empty state, and it has to be in the bytes: the server
// answers whether there are any listings and the section starts from that answer.
export default async function Page() {
  const initialVendorsEmpty = await loadVendorsEmpty();
  return <Home initialVendorsEmpty={initialVendorsEmpty} />;
}
